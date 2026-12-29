import {
  Bot,
  Check,
  Copy,
  Database,
  ExternalLink,
  Sparkles,
  Wrench,
  X,
} from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { translateCategory, useTranslation } from "../i18n";
import { ApiRequestError, dalilApi, isSafeHttpUrl } from "../lib/apiClient";
import type {
  AiRecommendResponse,
  DataGovTnSearchResponse,
  GoalRecipeResponse,
} from "../types/api";
import { DebugAssistantCard } from "./DebugAssistantCard";
import { McpSetupCard } from "./McpSetupCard";
import { ErrorBanner } from "./StateBlocks";

export type AiPanelTab = "goal" | "debug" | "ckan" | "mcp";

interface AiSidePanelProps {
  open: boolean;
  initialTab?: AiPanelTab;
  onClose: () => void;
}

export function AiSidePanel({
  open,
  initialTab = "goal",
  onClose,
}: AiSidePanelProps) {
  const { t } = useTranslation();
  const [tab, setTab] = useState<AiPanelTab>(initialTab);
  const panelRef = useRef<HTMLDivElement | null>(null);
  const closeButtonRef = useRef<HTMLButtonElement | null>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);

  // Goal-to-Stack + Catalog Recommendations state
  const [goalInput, setGoalInput] = useState("");
  const [goalLoading, setGoalLoading] = useState(false);
  const [goalError, setGoalError] = useState<string | null>(null);
  const [recipe, setRecipe] = useState<GoalRecipeResponse | null>(null);
  const [recommendations, setRecommendations] =
    useState<AiRecommendResponse | null>(null);
  const [copiedStep, setCopiedStep] = useState<number | null>(null);

  // data.gov.tn CKAN search state
  const [ckanQuery, setCkanQuery] = useState("");
  const [ckanLoading, setCkanLoading] = useState(false);
  const [ckanError, setCkanError] = useState<string | null>(null);
  const [ckanResults, setCkanResults] =
    useState<DataGovTnSearchResponse | null>(null);

  useEffect(() => {
    setTab(initialTab);
  }, [initialTab]);

  useEffect(() => {
    if (!open) {
      if (previousFocusRef.current && typeof previousFocusRef.current.focus === "function") {
        previousFocusRef.current.focus();
        previousFocusRef.current = null;
      }
      return;
    }

    previousFocusRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const focusTimer = window.setTimeout(() => {
      closeButtonRef.current?.focus();
    }, 0);

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        onClose();
        return;
      }
      if (e.key === "Tab" && panelRef.current) {
        const focusables = Array.from(
          panelRef.current.querySelectorAll<HTMLElement>(
            'a[href], button:not([disabled]), textarea:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])'
          )
        ).filter((el) => el.offsetParent !== null || el === document.activeElement);
        if (focusables.length === 0) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.clearTimeout(focusTimer);
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [open, onClose]);

  if (!open) return null;

  const runGoalToStack = async (goalText: string) => {
    setGoalLoading(true);
    setGoalError(null);
    setRecommendations(null);
    try {
      const res = await dalilApi.createRecipe(goalText);
      setRecipe(res);
    } catch (err) {
      setGoalError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setGoalLoading(false);
    }
  };

  const runQuickRecommend = async () => {
    if (!goalInput.trim()) return;
    setGoalLoading(true);
    setGoalError(null);
    setRecipe(null);
    try {
      const res = await dalilApi.recommendApis(goalInput);
      setRecommendations(res);
    } catch (err) {
      setGoalError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setGoalLoading(false);
    }
  };

  const handleGoalSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!goalInput.trim()) return;
    await runGoalToStack(goalInput);
  };

  const handleCopyStarter = async (stepNumber: number, code: string) => {
    try {
      await navigator.clipboard.writeText(code);
      setCopiedStep(stepNumber);
      window.setTimeout(() => setCopiedStep(null), 2000);
    } catch {
      // Clipboard blocked
    }
  };

  const handleCkanSearch = async (e: FormEvent) => {
    e.preventDefault();
    setCkanLoading(true);
    setCkanError(null);
    try {
      const res = await dalilApi.searchDataGovTn(ckanQuery, 8);
      setCkanResults(res);
    } catch (err) {
      setCkanError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setCkanLoading(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-ink/40 backdrop-blur-[1px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="ai-panel-title"
    >
      <div
        ref={panelRef}
        className="flex h-full w-full max-w-xl flex-col border-s border-hairline bg-surface shadow-2xl"
      >
        {/* Header */}
        <div className="flex items-start justify-between gap-3 border-b border-hairline px-5 py-4">
          <div>
            <h2
              id="ai-panel-title"
              className="flex items-center gap-2 text-lg font-bold text-ink"
            >
              <Sparkles className="h-5 w-5 text-cobalt" aria-hidden="true" />
              <span>{t("ai.panelTitle")}</span>
            </h2>
            <p className="mt-1 text-xs text-stone">{t("ai.panelSubtitle")}</p>
          </div>
          <button
            ref={closeButtonRef}
            type="button"
            aria-label={t("ai.closePanel")}
            onClick={onClose}
            className="flex h-9 w-9 items-center justify-center rounded-lg border border-hairline bg-canvas text-stone hover:text-ink"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        {/* Mode Tabs */}
        <div
          role="tablist"
          aria-label="Assistant modes"
          className="grid grid-cols-4 gap-1 border-b border-hairline bg-canvas px-4 py-2.5"
        >
          {(
            [
              { id: "goal", label: t("ai.tabGoal"), icon: Sparkles },
              { id: "debug", label: t("ai.tabDebug"), icon: Wrench },
              { id: "ckan", label: t("ai.tabOpenData"), icon: Database },
              { id: "mcp", label: t("ai.tabMcp"), icon: Bot },
            ] as const
          ).map((item) => {
            const Icon = item.icon;
            const selected = tab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                role="tab"
                aria-selected={selected}
                onClick={() => setTab(item.id)}
                className={`inline-flex min-h-[36px] items-center justify-center gap-1.5 rounded-lg px-2 text-xs font-semibold transition-colors ${
                  selected
                    ? "bg-cobalt text-white"
                    : "text-stone hover:bg-surface hover:text-ink"
                }`}
              >
                <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </div>

        {/* Body */}
        <div className="min-w-0 flex-1 overflow-y-auto p-5 space-y-5">
          {tab === "goal" && (
            <div className="space-y-4">
              <form onSubmit={handleGoalSubmit} className="space-y-3">
                <label
                  htmlFor="ai-goal-input"
                  className="block text-xs font-semibold text-ink"
                >
                  {t("ai.goalLabel")}
                </label>
                <textarea
                  id="ai-goal-input"
                  rows={3}
                  required
                  value={goalInput}
                  onChange={(e) => setGoalInput(e.target.value)}
                  placeholder={t("ai.goalPlaceholder")}
                  className="w-full rounded-xl border border-hairline bg-canvas px-3 py-2 text-sm text-ink"
                />

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      const demoGoal = "a delivery app with online payment";
                      setGoalInput(demoGoal);
                      void runGoalToStack(demoGoal);
                    }}
                    className="rounded-full border border-cobalt/30 bg-cobalt-soft px-3 py-1 text-xs font-semibold text-cobalt hover:bg-cobalt hover:text-white"
                  >
                    {t("ai.goalExampleChip")}
                  </button>
                </div>

                <div className="flex flex-wrap gap-2">
                  <button
                    type="submit"
                    disabled={goalLoading}
                    className="min-h-[40px] rounded-xl bg-cobalt px-4 py-2 text-xs font-semibold text-white hover:bg-cobalt-hover disabled:opacity-50"
                  >
                    {goalLoading ? t("ai.building") : t("ai.goalSubmit")}
                  </button>
                  <button
                    type="button"
                    disabled={goalLoading || !goalInput.trim()}
                    onClick={runQuickRecommend}
                    className="min-h-[40px] rounded-xl border border-hairline bg-canvas px-4 py-2 text-xs font-semibold text-ink hover:bg-hairline/40 disabled:opacity-50"
                  >
                    {t("ai.recommendSubmit")}
                  </button>
                </div>
              </form>

              {goalError && <ErrorBanner message={goalError} />}

              {recipe && (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-hairline bg-canvas px-3.5 py-2.5 text-xs">
                    <span className="font-semibold text-ink">{recipe.summary}</span>
                    <span className="rounded-full border border-hairline bg-surface px-2.5 py-0.5 text-[11px] font-semibold text-cobalt">
                      {recipe.generation_mode === "gemini"
                        ? t("ai.modeGemini")
                        : t("ai.modeFallback")}
                    </span>
                  </div>

                  {recipe.steps.length === 0 ? (
                    <p className="text-sm text-stone">{t("ai.goalNoMatch")}</p>
                  ) : (
                    <ol className="space-y-3">
                      {recipe.steps.map((step) => (
                        <li
                          key={step.step_number}
                          className="rounded-2xl border border-hairline bg-canvas p-4 space-y-2.5"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-mono text-xs font-bold text-cobalt">
                              {t("ai.stepLabel", { step: step.step_number })}
                            </span>
                            <Link
                              to={`/apis/${step.api_slug}`}
                              onClick={onClose}
                              className="text-xs font-semibold text-cobalt hover:underline"
                            >
                              {step.api_name} →
                            </Link>
                          </div>
                          <h3 className="text-sm font-bold text-ink">
                            {step.title}
                          </h3>
                          <p className="text-xs text-stone">{step.reason}</p>
                          <div className="relative rounded-xl bg-ink p-3 text-canvas">
                            <button
                              type="button"
                              onClick={() =>
                                handleCopyStarter(
                                  step.step_number,
                                  step.starter_code
                                )
                              }
                              className="mb-2 inline-flex items-center gap-1 rounded bg-white/10 px-2 py-1 text-[11px] font-semibold text-white hover:bg-white/20"
                            >
                              {copiedStep === step.step_number ? (
                                <>
                                  <Check className="h-3 w-3" aria-hidden="true" />
                                  <span>{t("snippets.copiedButton")}</span>
                                </>
                              ) : (
                                <>
                                  <Copy className="h-3 w-3" aria-hidden="true" />
                                  <span>{t("snippets.copyButton")}</span>
                                </>
                              )}
                            </button>
                            <pre
                              dir="ltr"
                              className="overflow-x-auto text-left font-mono text-[11px] leading-relaxed"
                            >
                              <code>{step.starter_code}</code>
                            </pre>
                          </div>
                        </li>
                      ))}
                    </ol>
                  )}
                </div>
              )}

              {recommendations && (
                <div className="space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-hairline bg-canvas px-3.5 py-2.5 text-xs">
                    <span className="font-semibold text-ink">
                      {recommendations.summary}
                    </span>
                    <span className="rounded-full border border-hairline bg-surface px-2.5 py-0.5 text-[11px] font-semibold text-cobalt">
                      {recommendations.generation_mode === "gemini"
                        ? t("ai.modeGemini")
                        : t("ai.modeFallback")}
                    </span>
                  </div>

                  <ul className="space-y-2.5">
                    {recommendations.items.map((item) => (
                      <li
                        key={item.slug}
                        className="rounded-xl border border-hairline bg-canvas p-3.5"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <Link
                            to={`/apis/${item.slug}`}
                            onClick={onClose}
                            className="text-sm font-bold text-cobalt hover:underline"
                          >
                            {item.name}
                          </Link>
                          <span className="rounded border border-hairline bg-surface px-2 py-0.5 text-[11px] text-stone">
                            {translateCategory(t, item.category)}
                          </span>
                        </div>
                        <p className="mt-1 text-xs text-stone">{item.reason}</p>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          {tab === "debug" && <DebugAssistantCard compact />}

          {tab === "mcp" && <McpSetupCard compact />}

          {tab === "ckan" && (
            <div className="space-y-4">
              <div>
                <h3 className="text-base font-bold text-ink">{t("ai.ckanTitle")}</h3>
                <p className="mt-1 text-xs text-stone">{t("ai.ckanSubtitle")}</p>
              </div>

              <form onSubmit={handleCkanSearch} className="flex gap-2">
                <label htmlFor="ckan-search-input" className="sr-only">
                  {t("ai.ckanLabel")}
                </label>
                <input
                  id="ckan-search-input"
                  type="search"
                  value={ckanQuery}
                  onChange={(e) => setCkanQuery(e.target.value)}
                  placeholder={t("ai.ckanPlaceholder")}
                  className="flex-1 min-h-[42px] rounded-xl border border-hairline bg-canvas px-3 text-sm text-ink"
                />
                <button
                  type="submit"
                  disabled={ckanLoading}
                  className="min-h-[42px] rounded-xl bg-cobalt px-4 text-xs font-semibold text-white hover:bg-cobalt-hover disabled:opacity-50"
                >
                  {ckanLoading ? t("ai.building") : t("ai.ckanSubmit")}
                </button>
              </form>

              {ckanError && <ErrorBanner message={ckanError} />}

              {ckanResults && (
                <div className="space-y-3">
                  <p className="font-mono text-xs text-stone">
                    {t("ai.ckanCount", { count: ckanResults.count })}
                  </p>
                  {ckanResults.items.length === 0 ? (
                    <p className="text-sm text-stone">{t("ai.ckanEmpty")}</p>
                  ) : (
                    <ul className="space-y-3">
                      {ckanResults.items.map((ds) => {
                        const safePortal = isSafeHttpUrl(ds.portal_url)
                          ? ds.portal_url
                          : null;
                        return (
                          <li
                            key={ds.id}
                            className="rounded-xl border border-hairline bg-canvas p-4 space-y-2"
                          >
                            <div className="flex items-start justify-between gap-2">
                              <h4 className="text-sm font-bold text-ink">
                                {ds.title}
                              </h4>
                              {safePortal && (
                                <a
                                  href={safePortal}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="inline-flex shrink-0 items-center gap-1 text-xs font-semibold text-cobalt hover:underline"
                                >
                                  <span>{t("ai.ckanDatasetLink")}</span>
                                  <ExternalLink className="h-3 w-3" aria-hidden="true" />
                                </a>
                              )}
                            </div>
                            {ds.organization && (
                              <p className="text-xs font-medium text-cobalt">
                                {ds.organization}
                              </p>
                            )}
                            {ds.notes && (
                              <p className="text-xs text-stone">{ds.notes}</p>
                            )}
                            {ds.resources.length > 0 && (
                              <div className="flex flex-wrap gap-1.5 pt-1">
                                {ds.resources.map((res, idx) => (
                                  <span
                                    key={idx}
                                    className="rounded border border-hairline bg-surface px-2 py-0.5 font-mono text-[10px] text-stone"
                                  >
                                    {res.format}
                                  </span>
                                ))}
                              </div>
                            )}
                          </li>
                        );
                      })}
                    </ul>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
