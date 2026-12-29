import type { ApiEntry } from "../types/api";

export type SnippetLang = "curl" | "python" | "javascript";

function buildAuthHeaders(api: ApiEntry): {
  headerName: string | null;
  headerValue: string | null;
} {
  const customHeader =
    typeof api.auth_passport?.header === "string"
      ? api.auth_passport.header.trim()
      : "";

  if (customHeader.includes(":")) {
    const idx = customHeader.indexOf(":");
    return {
      headerName: customHeader.slice(0, idx).trim(),
      headerValue: customHeader.slice(idx + 1).trim(),
    };
  }

  switch (api.auth_method) {
    case "api_key":
      return { headerName: "x-api-key", headerValue: "YOUR_API_KEY" };
    case "oauth2":
      return { headerName: "Authorization", headerValue: "Bearer YOUR_ACCESS_TOKEN" };
    case "basic":
      return { headerName: "Authorization", headerValue: "Basic YOUR_BASE64_CREDENTIALS" };
    case "hmac":
      return { headerName: "X-Signature", headerValue: "YOUR_HMAC_SHA256_SIGNATURE" };
    default:
      return { headerName: null, headerValue: null };
  }
}

export function resolveSnippetTargetUrl(api: ApiEntry): string {
  const sampleEndpoint =
    typeof api.auth_passport?.sample_endpoint === "string"
      ? api.auth_passport.sample_endpoint.trim()
      : "";
  if (sampleEndpoint.startsWith("https://")) {
    return sampleEndpoint;
  }

  const defUrl = (api.definition_url || "").trim();
  const baseUrl = (api.base_url || "").trim();
  if (!defUrl) return baseUrl;
  if (!baseUrl) return defUrl;

  try {
    const defParsed = new URL(defUrl);
    const baseParsed = new URL(baseUrl);
    const sameHost = defParsed.host.toLowerCase() === baseParsed.host.toLowerCase();
    if (
      api.definition_format === "openapi" ||
      (sameHost && defParsed.pathname !== "" && defParsed.pathname !== "/")
    ) {
      return defUrl;
    }
    return baseUrl;
  } catch {
    return baseUrl || defUrl;
  }
}

export function buildApiSnippets(api: ApiEntry): Record<SnippetLang, string> {
  const targetUrl = resolveSnippetTargetUrl(api);
  const { headerName, headerValue } = buildAuthHeaders(api);

  const curlLines = [`curl -sS -X GET "${targetUrl}"`, `  -H "Accept: application/json"`];
  if (headerName && headerValue) {
    curlLines.push(`  -H "${headerName}: ${headerValue}"`);
  }

  const pyHeaders = [`    "Accept": "application/json",`];
  if (headerName && headerValue) {
    pyHeaders.push(`    "${headerName}": "${headerValue}",`);
  }

  const pythonSnippet = [
    "import httpx",
    "",
    `url = "${targetUrl}"`,
    "headers = {",
    ...pyHeaders,
    "}",
    "",
    "with httpx.Client(timeout=10.0) as client:",
    "    response = client.get(url, headers=headers)",
    "    response.raise_for_status()",
    "    print(response.text)",
  ].join("\n");

  const jsHeaders = [`    Accept: "application/json",`];
  if (headerName && headerValue) {
    jsHeaders.push(`    "${headerName}": "${headerValue}",`);
  }

  const jsSnippet = [
    `const response = await fetch("${targetUrl}", {`,
    '  method: "GET",',
    "  headers: {",
    ...jsHeaders,
    "  },",
    "});",
    "",
    "if (!response.ok) {",
    '  throw new Error(`HTTP ${response.status}`);',
    "}",
    "const body = await response.text();",
    "console.log(body);",
  ].join("\n");

  return {
    curl: curlLines.join(" \\\n"),
    python: pythonSnippet,
    javascript: jsSnippet,
  };
}
