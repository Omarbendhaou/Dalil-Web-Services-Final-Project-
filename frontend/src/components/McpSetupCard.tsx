import { Bot, Check, Copy } from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "../i18n";

interface McpSetupCardProps {
  apiSlug?: string;
  apiName?: string;
  compact?: boolean;
}

export function McpSetupCard({
  apiSlug,
  apiName,
  compact = false,
}: McpSetupCardProps) {
  const { t } = useTranslation();
  const [mode, setMode] = useState<"http" | "stdio">("http");
  const [copied, setCopied] = useState(false);

  const configs = useMemo(() => {
    const explicitMcp = import.meta.env.VITE_MCP_HTTP_URL?.trim();
    const apiHost = import.meta.env.VITE_API_HOST?.trim();
    const httpOrigin = explicitMcp
      ? explicitMcp.replace(/\/+$/, "")
      : apiHost
        ? `${(apiHost.startsWith("http") ? apiHost : `https://${apiHost}`).replace(/\/+$/, "")}/mcp`
        : typeof window !== "undefined" && window.location.hostname
          ? `${window.location.protocol}//${window.location.hostname}:8000/mcp`
          : "http://localhost:8000/mcp";

    return {
      http: JSON.stringify(
        {
          mcpServers: {
            dalil: {
              type: "streamable-http",
              url: httpOrigin,
            },
          },
        },
        null,
        2
      ),
      stdio: JSON.stringify(
        {
          mcpServers: {
            dalil: {
              command: "python",
              args: ["-m", "app.mcp_server"],
              cwd: "./backend",
            },
          },
        },
        null,
        2
      ),
    };
  }, []);

  const agentPrompt = apiSlug
    ? `Use Dalil MCP tools only: inspect live Proof and Auth Passport for "${apiSlug}" (${apiName ?? apiSlug}) with get_api_proof, and show me starter integration code.`
    : 'Use Dalil MCP tools only: search_apis, get_api_proof, and goal_to_stack to plan "a delivery app with online payment" in Tunisia.';

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(configs[mode]);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard unavailable
    }
  };

  return (
    <div
      className={
        compact
          ? "space-y-4"
          : "rounded-2xl border border-hairline bg-surface p-5 space-y-3.5"
      }
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex items-start gap-2">
          <Bot className="mt-0.5 h-4 w-4 shrink-0 text-cobalt" aria-hidden="true" />
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-sm font-bold text-ink">{t("mcp.title")}</h3>
              <span className="rounded-full border border-emeraldProof/30 bg-emeraldProof-soft px-2 py-0.5 font-mono text-[10px] font-semibold text-emeraldProof">
                {t("mcp.readOnlyBadge")}
              </span>
            </div>
            <p className="mt-1 text-xs text-stone">{t("mcp.subtitle")}</p>
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div
          role="tablist"
          aria-label="MCP transport mode"
          className="inline-flex rounded-lg border border-hairline bg-canvas p-0.5"
        >
          {(
            [
              { id: "http", label: t("mcp.modeHttp") },
              { id: "stdio", label: t("mcp.modeStdio") },
            ] as const
          ).map((item) => (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={mode === item.id}
              onClick={() => setMode(item.id)}
              className={`rounded-md px-2.5 py-1 text-[11px] font-semibold transition-colors ${
                mode === item.id
                  ? "bg-cobalt text-white"
                  : "text-stone hover:text-ink"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>

        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex min-h-[34px] items-center gap-1.5 rounded-lg border border-cobalt/30 bg-cobalt-soft px-3 py-1 text-xs font-semibold text-cobalt hover:bg-cobalt hover:text-white"
        >
          {copied ? (
            <>
              <Check className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{t("mcp.copiedSetup")}</span>
            </>
          ) : (
            <>
              <Copy className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{t("mcp.copySetup")}</span>
            </>
          )}
        </button>
      </div>

      <p className="sr-only" aria-live="polite">
        {copied ? t("mcp.copiedAnnouncement", { mode }) : ""}
      </p>

      <pre
        dir="ltr"
        className="overflow-x-auto rounded-xl bg-ink p-3 text-left font-mono text-[11px] leading-relaxed text-canvas"
      >
        <code>{configs[mode]}</code>
      </pre>

      <div className="rounded-xl border border-hairline bg-canvas p-3 text-xs">
        <p className="font-semibold text-ink">{t("mcp.agentPromptTitle")}</p>
        <p className="mt-1 font-mono text-[11px] text-stone">{agentPrompt}</p>
      </div>
    </div>
  );
}
