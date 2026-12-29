"""Read-only Dalil MCP Server (official mcp==2.x SDK, HTTP Streamable + stdio)."""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import SessionLocal, get_db
from app.services.mcp_tools import mcp_get_api_proof, mcp_goal_to_stack, mcp_search_apis

_READ_ONLY_ANNOTATIONS = ToolAnnotations(
    readOnlyHint=True,
    destructiveHint=False,
    idempotentHint=True,
    openWorldHint=False,
)


@contextmanager
def _open_db_session() -> Generator[Session, None, None]:
    """Open a DB session, honoring FastAPI dependency overrides during tests."""
    override = None
    try:
        from app.main import app as fastapi_app

        override = fastapi_app.dependency_overrides.get(get_db)
    except ImportError:
        override = None

    if override is not None:
        gen = override()
        db = next(gen)
        try:
            yield db
        finally:
            try:
                next(gen)
            except StopIteration:
                pass
    else:
        with SessionLocal() as db:
            yield db


def create_dalil_mcp_server() -> MCPServer:
    """Create the read-only Dalil MCPServer instance with all 3 catalog tools."""
    settings = get_settings()
    server = MCPServer(
        name="Dalil",
        title="Dalil Tunisian API Catalog MCP",
        version=settings.APP_VERSION,
        description=(
            "Read-only MCP server for discovering verified Tunisian APIs, inspecting Proof "
            "health checks, and generating catalog-only Goal-to-Stack plans."
        ),
        instructions=(
            "All tools on this server are strictly read-only. Never invent Tunisian APIs or "
            "capabilities that are not returned by search_apis, get_api_proof, or goal_to_stack."
        ),
    )

    @server.tool(
        name="search_apis",
        description=(
            "Search approved Tunisian APIs in Dalil's catalog by keyword, category, platform, "
            "tag, or environment. Returns Proof metrics, ratings, and verification notes."
        ),
        annotations=_READ_ONLY_ANNOTATIONS,
    )
    def search_apis(
        query: str = "",
        category: str = "",
        platform: str = "",
        tag: str = "",
        environment: str = "",
        limit: int = 10,
    ) -> dict:
        with _open_db_session() as db:
            return mcp_search_apis(
                db,
                query=query,
                category=category,
                platform=platform,
                tag=tag,
                environment=environment,
                limit=limit,
                transport="mcp",
            )

    @server.tool(
        name="get_api_proof",
        description=(
            "Read Proof verification metrics (uptime_pct, avg_latency_ms, check_count, "
            "latest_result_kind, time_window), recent check logs, GitHub activity signal, "
            "and Auth Passport details for an approved API slug."
        ),
        annotations=_READ_ONLY_ANNOTATIONS,
    )
    def get_api_proof(slug: str, limit: int = 10) -> dict:
        with _open_db_session() as db:
            return mcp_get_api_proof(db, slug=slug, limit=limit, transport="mcp")

    @server.tool(
        name="goal_to_stack",
        description=(
            "Convert a developer goal (e.g., 'a delivery app with online payment') into ordered "
            "integration steps using ONLY APIs in Dalil's catalog, with reasons and starter code."
        ),
        annotations=_READ_ONLY_ANNOTATIONS,
    )
    async def goal_to_stack(goal: str) -> dict:
        with _open_db_session() as db:
            return await mcp_goal_to_stack(db, goal=goal, transport="mcp")

    return server


mcp_server = create_dalil_mcp_server()


def build_mcp_http_app():
    """Construct a fresh Streamable HTTP ASGI app + session manager."""
    settings = get_settings()
    allowed_hosts = [
        "127.0.0.1",
        "127.0.0.1:*",
        "localhost",
        "localhost:*",
        "api",
        "api:*",
        "testserver",
        "testserver:*",
        *settings.mcp_allowed_hosts_list,
    ]
    allowed_origins = [
        "http://127.0.0.1:*",
        "http://localhost:*",
        "http://api:*",
        *settings.cors_origins_list,
    ]
    return mcp_server.streamable_http_app(
        streamable_http_path="/mcp",
        json_response=True,
        stateless_http=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=allowed_hosts,
            allowed_origins=allowed_origins,
        ),
    )


class DynamicMcpAsgiApp:
    """ASGI callable delegating to a fresh MCP session manager per app lifespan."""

    def __init__(self) -> None:
        self._starlette_app = build_mcp_http_app()

    def refresh_session_manager(self):
        self._starlette_app = build_mcp_http_app()
        return mcp_server.session_manager

    async def __call__(self, scope, receive, send) -> None:
        await self._starlette_app(scope, receive, send)


mcp_http_asgi = DynamicMcpAsgiApp()


if __name__ == "__main__":
    mcp_server.run(transport="stdio")
