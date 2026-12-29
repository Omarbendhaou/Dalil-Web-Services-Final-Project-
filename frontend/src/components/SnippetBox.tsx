import { Check, Copy, KeyRound, ShieldAlert } from "lucide-react";
import { useMemo, useState } from "react";
import { translateAuthMethod, useTranslation } from "../i18n";
import { localizePassportText } from "../lib/localizeDetails";
import { buildApiSnippets, type SnippetLang } from "../lib/snippets";
import type { ApiEntry } from "../types/api";

const TABS: { id: SnippetLang; label: string }[] = [
  { id: "curl", label: "cURL" },
  { id: "python", label: "Python (httpx)" },
  { id: "javascript", label: "JavaScript (fetch)" },
];

export function SnippetBox({ api }: { api: ApiEntry }) {
  const { lang, t } = useTranslation();
  const [activeTab, setActiveTab] = useState<SnippetLang>("curl");
  const [copiedLang, setCopiedLang] = useState<SnippetLang | null>(null);

  const snippets = useMemo(() => buildApiSnippets(api), [api]);
  const warnings = Array.isArray(api.auth_passport?.warnings)
    ? api.auth_passport.warnings
    : [];
  const authNotes =
    typeof api.auth_passport?.notes === "string" ? api.auth_passport.notes : null;
  const authHeader =
    typeof api.auth_passport?.header === "string" ? api.auth_passport.header : null;
  const authSampleCurl =
    typeof api.auth_passport?.sample_code?.curl === "string"
      ? api.auth_passport.sample_code.curl
      : null;

  const handleCopy = async () => {
    const text = snippets[activeTab];
    try {
      await navigator.clipboard.writeText(text);
      setCopiedLang(activeTab);
      window.setTimeout(() => setCopiedLang(null), 2000);
    } catch {
      // Fallback ignored if clipboard blocked
    }
  };

  const activeLabel = TABS.find((tab) => tab.id === activeTab)?.label ?? activeTab;

  return (
    <section
      aria-labelledby="use-this-api-heading"
      className="rounded-2xl border border-hairline bg-surface p-5 sm:p-6"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="use-this-api-heading" className="text-xl font-bold text-ink">
            {t("snippets.title")}
          </h2>
          <p className="mt-1 text-sm text-stone">{t("snippets.subtitle")}</p>
        </div>

        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex min-h-[40px] items-center gap-2 rounded-lg border border-cobalt/30 bg-cobalt-soft px-3.5 py-2 text-xs font-semibold text-cobalt transition-colors hover:bg-cobalt hover:text-white"
        >
          {copiedLang === activeTab ? (
            <>
              <Check className="h-4 w-4" aria-hidden="true" />
              <span>{t("snippets.copiedButton")}</span>
            </>
          ) : (
            <>
              <Copy className="h-4 w-4" aria-hidden="true" />
              <span>{t("snippets.copyButton")}</span>
            </>
          )}
        </button>
      </div>

      <p className="sr-only" aria-live="polite">
        {copiedLang === activeTab
          ? t("snippets.copiedAnnouncement", { lang: activeLabel })
          : ""}
      </p>

      <div
        role="tablist"
        aria-label="Code snippet languages"
        className="mt-4 flex flex-wrap gap-2 border-b border-hairline pb-3"
      >
        {TABS.map((tab) => {
          const selected = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              role="tab"
              type="button"
              aria-selected={selected}
              onClick={() => setActiveTab(tab.id)}
              className={`min-h-[36px] rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                selected
                  ? "bg-cobalt text-white"
                  : "bg-canvas text-stone hover:bg-hairline/60 hover:text-ink"
              }`}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      <div
        role="tabpanel"
        aria-label={activeLabel}
        dir="ltr"
        className="mt-3 overflow-x-auto rounded-xl bg-ink p-4 text-left text-sm text-canvas"
      >
        <pre className="font-mono text-xs leading-relaxed sm:text-[13px]">
          <code>{snippets[activeTab]}</code>
        </pre>
      </div>

      <div className="mt-5 grid gap-3 sm:grid-cols-2">
        <div className="min-w-0 rounded-xl border border-hairline bg-canvas p-4">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-cobalt">
            <KeyRound className="h-4 w-4" aria-hidden="true" />
            <span>{t("snippets.authPassportTitle")}</span>
          </div>
          <p className="mt-2 text-xs font-semibold text-ink">
            {t("snippets.authMethodPrefix")}: {translateAuthMethod(t, api.auth_method)}
          </p>
          {authHeader && (
            <p className="mt-1 break-all font-mono text-xs text-stone">
              {authHeader}
            </p>
          )}
          {authNotes && (
            <p className="mt-2 text-xs text-stone">
              {localizePassportText(t, lang, authNotes)}
            </p>
          )}
          {authSampleCurl && (
            <pre
              dir="ltr"
              className="mt-2.5 overflow-x-auto rounded-lg bg-ink p-2.5 text-left font-mono text-[11px] text-canvas"
            >
              <code>{authSampleCurl}</code>
            </pre>
          )}
        </div>

        <div className="min-w-0 rounded-xl border border-hairline bg-canvas p-4">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-saffron">
            <ShieldAlert className="h-4 w-4" aria-hidden="true" />
            <span>{t("snippets.warningsTitle")}</span>
          </div>
          {warnings.length > 0 ? (
            <ul className="mt-2 list-disc space-y-1 ps-4 text-xs text-stone">
              {warnings.map((warning, idx) => (
                <li key={idx}>{localizePassportText(t, lang, warning)}</li>
              ))}
            </ul>
          ) : (
            <p className="mt-2 text-xs text-stone">
              {t("snippets.defaultWarning")}
            </p>
          )}
        </div>
      </div>
    </section>
  );
}
