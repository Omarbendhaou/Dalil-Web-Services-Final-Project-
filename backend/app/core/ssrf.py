"""SSRF and DNS-rebinding protection for user-submitted URLs."""

from collections.abc import Callable
import ipaddress
import socket
from urllib.parse import urlparse

import httpcore
import httpx

from app.core.errors import AppError

IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address
ResolverFn = Callable[[str, int], list[IPAddress]]

_BLOCKED_HOSTNAMES = {
    "localhost",
    "localhost.localdomain",
    "ip6-localhost",
    "ip6-loopback",
    "metadata.google.internal",
}
_BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".home", ".arpa")


def is_public_ip(ip: IPAddress) -> bool:
    """Return True only if the IP is globally routable and not private/reserved/mapped."""
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return is_public_ip(ip.ipv4_mapped)

    if (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
        or not ip.is_global
    ):
        return False
    return True


def default_resolve_host_ips(hostname: str, port: int = 443) -> list[IPAddress]:
    """Resolve all A/AAAA IP addresses for a hostname using system DNS."""
    try:
        addr_infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise AppError(
            status_code=422,
            code="dns_resolution_failed",
            message=f"DNS resolution failed for hostname '{hostname}'.",
        ) from exc

    ips: list[IPAddress] = []
    for info in addr_infos:
        raw_ip = info[4][0].split("%")[0]
        parsed = ipaddress.ip_address(raw_ip)
        if parsed not in ips:
            ips.append(parsed)
    if not ips:
        raise AppError(
            status_code=422,
            code="dns_resolution_failed",
            message=f"Hostname '{hostname}' resolved to no IP addresses.",
        )
    return ips


def validate_public_https_url(
    raw_url: str,
    *,
    field_name: str = "url",
    resolver: ResolverFn | None = None,
) -> tuple[str, str, int, list[IPAddress]]:
    """Validate that raw_url is public HTTPS and resolves solely to public IPs.

    Returns (normalized_url, hostname, port, resolved_public_ips).
    """
    if "\x00" in raw_url:
        raise AppError(
            status_code=422,
            code="invalid_null_byte",
            message=f"{field_name} must not contain null characters.",
            details={"field": field_name},
        )
    candidate = raw_url.strip()
    parsed = urlparse(candidate)

    if parsed.scheme.lower() != "https":
        raise AppError(
            status_code=422,
            code="unsafe_url_scheme",
            message=f"{field_name} must use https://.",
            details={"field": field_name},
        )
    if parsed.username or parsed.password:
        raise AppError(
            status_code=422,
            code="unsafe_url_credentials",
            message=f"{field_name} must not contain embedded credentials.",
            details={"field": field_name},
        )
    if not parsed.hostname:
        raise AppError(
            status_code=422,
            code="invalid_url",
            message=f"{field_name} must include a valid hostname.",
            details={"field": field_name},
        )

    hostname = parsed.hostname.rstrip(".").lower()
    if hostname in _BLOCKED_HOSTNAMES or hostname.endswith(_BLOCKED_SUFFIXES):
        raise AppError(
            status_code=422,
            code="unsafe_url_host",
            message=f"{field_name} points to a blocked internal hostname.",
            details={"field": field_name},
        )

    try:
        port = parsed.port or 443
    except ValueError as exc:
        raise AppError(
            status_code=422,
            code="invalid_url_port",
            message=f"{field_name} has an invalid port.",
            details={"field": field_name},
        ) from exc

    # Reject literal private/loopback/link-local IPs immediately without DNS
    try:
        literal_ip = ipaddress.ip_address(hostname)
    except ValueError:
        literal_ip = None

    if literal_ip is not None:
        if not is_public_ip(literal_ip):
            raise AppError(
                status_code=422,
                code="ssrf_blocked_ip",
                message=f"{field_name} resolves to a non-public IP address.",
                details={"field": field_name},
            )
        return candidate, hostname, port, [literal_ip]

    resolve_fn = resolver or default_resolve_host_ips
    resolved_ips = resolve_fn(hostname, port)
    if not resolved_ips or any(not is_public_ip(ip) for ip in resolved_ips):
        raise AppError(
            status_code=422,
            code="ssrf_blocked_ip",
            message=f"{field_name} resolved to a non-public or forbidden IP address.",
            details={"field": field_name},
        )
    return candidate, hostname, port, resolved_ips


class _PinnedPublicIPBackend(httpcore.AnyIOBackend):
    """Network backend that pins TCP connections to the validated public IP."""

    def __init__(self, expected_host: str, pinned_ip: IPAddress) -> None:
        super().__init__()
        self._expected_host = expected_host
        self._pinned_ip = pinned_ip

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options=None,
    ) -> httpcore.AsyncNetworkStream:
        if host.rstrip(".").lower() != self._expected_host:
            raise AppError(
                status_code=422,
                code="unsafe_url_host",
                message="Unexpected outbound host connection blocked.",
            )
        if not is_public_ip(self._pinned_ip):
            raise AppError(
                status_code=422,
                code="ssrf_blocked_ip",
                message="Pinned IP is not public.",
            )
        return await super().connect_tcp(
            host=str(self._pinned_ip),
            port=port,
            timeout=timeout,
            local_address=local_address,
            socket_options=socket_options,
        )


def _build_pinned_transport(hostname: str, pinned_ip: IPAddress) -> httpx.AsyncHTTPTransport:
    transport = httpx.AsyncHTTPTransport(retries=0)
    transport._pool = httpcore.AsyncConnectionPool(
        network_backend=_PinnedPublicIPBackend(hostname, pinned_ip),
        max_connections=10,
    )
    return transport


async def safe_fetch_public_https(
    raw_url: str,
    *,
    method: str = "GET",
    timeout: float = 10.0,
    max_bytes: int = 1_048_576,
    headers: dict[str, str] | None = None,
    resolver: ResolverFn | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> httpx.Response:
    """Fetch a public HTTPS URL with SSRF, DNS-rebinding, redirect, and size protection.

    1. Validates public HTTPS and resolves all IPs (must all be public).
    2. Re-checks DNS before opening TCP and pins TCP directly to the validated IP
       (while keeping TLS SNI & Host header intact) to defeat DNS rebinding.
    3. Disables HTTP redirects (follow_redirects=False) and rejects 3xx responses.
    4. Caps response body size at max_bytes to prevent memory exhaustion.
    """
    resolve_fn = resolver or default_resolve_host_ips
    normalized_url, hostname, port, resolved_ips = validate_public_https_url(
        raw_url, resolver=resolve_fn
    )
    pinned_ip = resolved_ips[0]

    latest_ips = resolve_fn(hostname, port)
    if not latest_ips or any(not is_public_ip(ip) for ip in latest_ips) or pinned_ip not in latest_ips:
        raise AppError(
            status_code=422,
            code="dns_rebinding_detected",
            message="DNS resolution changed to an unsafe or unexpected IP address.",
        )

    active_transport = transport or _build_pinned_transport(hostname, pinned_ip)
    async with httpx.AsyncClient(
        timeout=timeout,
        follow_redirects=False,
        transport=active_transport,
    ) as client:
        async with client.stream(method.upper(), normalized_url, headers=headers) as streamed:
            if 300 <= streamed.status_code < 400:
                raise AppError(
                    status_code=422,
                    code="redirect_blocked",
                    message="HTTP redirects are blocked for security reasons.",
                    details={"status_code": streamed.status_code},
                )

            raw_length = streamed.headers.get("content-length")
            if raw_length is not None:
                try:
                    if int(raw_length) > max_bytes:
                        raise AppError(
                            status_code=422,
                            code="response_too_large",
                            message=f"Response exceeded maximum allowed size of {max_bytes} bytes.",
                            details={"max_bytes": max_bytes},
                        )
                except ValueError:
                    pass

            chunks: list[bytes] = []
            total_read = 0
            async for chunk in streamed.aiter_bytes():
                total_read += len(chunk)
                if total_read > max_bytes:
                    raise AppError(
                        status_code=422,
                        code="response_too_large",
                        message=f"Response exceeded maximum allowed size of {max_bytes} bytes.",
                        details={"max_bytes": max_bytes},
                    )
                chunks.append(chunk)

            body = b"".join(chunks)
            # streamed.aiter_bytes() already decoded transfer/content encodings; strip them so
            # constructing httpx.Response does not attempt to decompress already-decoded bytes.
            clean_headers = httpx.Headers(
                [
                    (k, v)
                    for k, v in streamed.headers.multi_items()
                    if k.lower() not in ("content-encoding", "transfer-encoding", "content-length")
                ]
            )
            return httpx.Response(
                status_code=streamed.status_code,
                headers=clean_headers,
                content=body,
                request=streamed.request,
            )
