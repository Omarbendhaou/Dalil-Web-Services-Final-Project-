import { ShieldCheck, Wrench } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useTranslation } from "../i18n";
import { ApiRequestError, dalilApi } from "../lib/apiClient";
import type { DebugAnalysisResponse } from "../types/api";
import { ErrorBanner } from "./StateBlocks";

interface DebugAssistantCardProps {
  apiSlug?: string;
  compact?: boolean;
}

export function DebugAssistantCard({
  apiSlug,
  compact = false,
}: DebugAssistantCardProps) {
  const { t } = useTranslation();
  const [requestText, setRequestText] = useState("");
  const [errorText, setErrorText] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<DebugAnalysisResponse | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await dalilApi.debugRequest(requestText, errorText, apiSlug);
      setResult(res);
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      className={
        compact
          ? "space-y-4"
          : "rounded-2xl border border-hairline bg-surface p-5 sm:p-6 space-y-4"
      }
    >
      <div className="flex items-start gap-2.5">
        <Wrench className="mt-0.5 h-5 w-5 shrink-0 text-cobalt" aria-hidden="true" />
        <div>
          <h3 className="text-base font-bold text-ink">{t("ai.debugTitle")}</h3>
          <p className="mt-1 inline-flex items-center gap-1.5 rounded-lg bg-emeraldProof-soft px-2.5 py-1 text-xs font-medium text-emeraldProof">
            <ShieldCheck className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>{t("ai.debugPrivacyNote")}</span>
          </p>
        </div>
      </div>

      {error && <ErrorBanner message={error} />}

      <form onSubmit={handleSubmit} className="space-y-3">
        <div>
          <label
            htmlFor={`debug-req-${apiSlug ?? "panel"}`}
            className="block text-xs font-semibold text-ink"
          >
            {t("ai.debugRequestLabel")}
          </label>
          <textarea
            id={`debug-req-${apiSlug ?? "panel"}`}
            rows={3}
            required
            value={requestText}
            onChange={(e) => setRequestText(e.target.value)}
            placeholder={t("ai.debugRequestPlaceholder")}
            className="mt-1 w-full rounded-xl border border-hairline bg-canvas px-3 py-2 font-mono text-xs text-ink"
          />
        </div>

        <div>
          <label
            htmlFor={`debug-err-${apiSlug ?? "panel"}`}
            className="block text-xs font-semibold text-ink"
          >
            {t("ai.debugErrorLabel")}
          </label>
          <textarea
            id={`debug-err-${apiSlug ?? "panel"}`}
            rows={2}
            required
            value={errorText}
            onChange={(e) => setErrorText(e.target.value)}
            placeholder={t("ai.debugErrorPlaceholder")}
            className="mt-1 w-full rounded-xl border border-hairline bg-canvas px-3 py-2 font-mono text-xs text-ink"
          />
        </div>

        <button
          type="submit"
          disabled={loading}
          className="min-h-[40px] rounded-xl bg-cobalt px-4 py-2 text-xs font-semibold text-white hover:bg-cobalt-hover disabled:opacity-50"
        >
          {loading ? t("ai.building") : t("ai.debugSubmit")}
        </button>
      </form>

      {result && (
        <div className="space-y-3 rounded-xl border border-hairline bg-canvas p-4 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-semibold text-ink">{result.summary}</span>
            <span className="rounded-full border border-hairline bg-surface px-2.5 py-0.5 font-mono text-[11px] text-cobalt">
              {result.generation_mode === "gemini"
                ? t("ai.modeGemini")
                : t("ai.modeFallback")}
            </span>
          </div>

          {result.redacted_types.length > 0 && (
            <div className="rounded-lg border border-saffron/30 bg-saffron-soft px-3 py-2 text-saffron">
              <strong>{t("ai.debugRedactedNotice")}</strong>{" "}
              <span className="font-mono">{result.redacted_types.join(", ")}</span>
              <pre
                dir="ltr"
                className="mt-1.5 whitespace-pre-wrap break-all text-left font-mono text-[11px] text-ink"
              >
                {result.redacted_request}
              </pre>
            </div>
          )}

          <div>
            <p className="font-bold text-ink">{t("ai.debugCauses")}</p>
            <ul className="mt-1 list-disc space-y-1 ps-4 text-stone">
              {result.likely_causes.map((cause, idx) => (
                <li key={idx}>{cause}</li>
              ))}
            </ul>
          </div>

          <div>
            <p className="font-bold text-ink">{t("ai.debugFixes")}</p>
            <ul className="mt-1 list-disc space-y-1 ps-4 text-ink">
              {result.suggested_fixes.map((fix, idx) => (
                <li key={idx}>{fix}</li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
