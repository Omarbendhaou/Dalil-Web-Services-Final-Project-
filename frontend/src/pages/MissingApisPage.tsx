import { CheckCircle2, Flame, ThumbsUp } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { ErrorBanner, SuccessBanner } from "../components/StateBlocks";
import { useAuth } from "../context/AuthContext";
import { translateStatus, useTranslation } from "../i18n";
import { ApiRequestError, dalilApi } from "../lib/apiClient";
import type { SearchRequestItem } from "../types/api";

export function MissingApisPage() {
  const { user } = useAuth();
  const { t } = useTranslation();

  const [statusFilter, setStatusFilter] = useState<"open" | "fulfilled" | "all">("open");
  const [items, setItems] = useState<SearchRequestItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [queryInput, setQueryInput] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const loadBoard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await dalilApi.listSearchRequests(statusFilter, 1, 30);
      setItems(res.items);
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setLoading(false);
    }
  }, [statusFilter, t]);

  useEffect(() => {
    void loadBoard();
  }, [loadBoard]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!queryInput.trim()) return;
    setSubmitting(true);
    setError(null);
    setNotice(null);
    try {
      const item = await dalilApi.createSearchRequest(queryInput.trim());
      setQueryInput("");
      const voteWord =
        item.votes === 1
          ? t("missingApis.voteSingular")
          : t("missingApis.votePlural");
      setNotice(
        t("missingApis.recordedNotice", {
          query: item.query_text,
          votes: `${item.votes} ${voteWord}`,
        })
      );
      await loadBoard();
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleVote = async (requestId: string) => {
    setBusyId(requestId);
    setError(null);
    setNotice(null);
    try {
      await dalilApi.voteSearchRequest(requestId);
      await loadBoard();
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setBusyId(null);
    }
  };

  const handleFulfill = async (requestId: string) => {
    setBusyId(requestId);
    setError(null);
    setNotice(null);
    try {
      await dalilApi.updateSearchRequest(requestId, "fulfilled");
      setNotice(t("missingApis.fulfilledNotice"));
      await loadBoard();
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6">
      <section className="rounded-3xl border border-hairline bg-surface p-6 sm:p-8 space-y-5">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold text-ink sm:text-3xl">
            <Flame className="h-6 w-6 text-saffron" aria-hidden="true" />
            <span>{t("missingApis.title")}</span>
          </h1>
          <p className="mt-2 text-sm text-stone">{t("missingApis.subtitle")}</p>
        </div>

        {user ? (
          <form onSubmit={handleSubmit} className="flex flex-col gap-2 sm:flex-row">
            <label htmlFor="missing-api-input" className="sr-only">
              {t("missingApis.submitLabel")}
            </label>
            <input
              id="missing-api-input"
              type="text"
              required
              minLength={2}
              maxLength={200}
              value={queryInput}
              onChange={(e) => setQueryInput(e.target.value)}
              placeholder={t("missingApis.submitPlaceholder")}
              className="flex-1 min-h-[44px] rounded-xl border border-hairline bg-canvas px-4 text-sm text-ink"
            />
            <button
              type="submit"
              disabled={submitting}
              className="min-h-[44px] rounded-xl bg-cobalt px-5 py-2 text-sm font-semibold text-white hover:bg-cobalt-hover disabled:opacity-50"
            >
              {submitting
                ? t("missingApis.submitting")
                : t("missingApis.submitButton")}
            </button>
          </form>
        ) : (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-hairline bg-canvas px-4 py-3 text-sm">
            <p className="text-stone">{t("missingApis.signInToSubmit")}</p>
            <Link
              to="/auth"
              state={{ from: "/missing-apis" }}
              className="inline-flex min-h-[38px] items-center rounded-xl bg-cobalt px-4 py-1.5 text-xs font-semibold text-white hover:bg-cobalt-hover"
            >
              {t("nav.signIn")}
            </Link>
          </div>
        )}

        <div
          role="tablist"
          aria-label="Missing API status filter"
          className="flex flex-wrap gap-2"
        >
          {(
            [
              { id: "open", label: t("missingApis.tabOpen") },
              { id: "fulfilled", label: t("missingApis.tabFulfilled") },
              { id: "all", label: t("missingApis.tabAll") },
            ] as const
          ).map((tab) => (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={statusFilter === tab.id}
              onClick={() => setStatusFilter(tab.id)}
              className={`min-h-[36px] rounded-xl px-4 py-1 text-xs font-semibold transition-colors ${
                statusFilter === tab.id
                  ? "bg-cobalt text-white"
                  : "border border-hairline bg-canvas text-stone hover:text-ink"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </section>

      {notice && <SuccessBanner message={notice} />}
      {error && <ErrorBanner message={error} onRetry={loadBoard} />}

      {loading ? (
        <div
          role="status"
          aria-busy="true"
          className="rounded-2xl border border-hairline bg-surface p-6 text-sm text-stone"
        >
          {t("missingApis.loading")}
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-hairline bg-surface p-10 text-center text-sm text-stone">
          {t("missingApis.empty")}
        </div>
      ) : (
        <ul className="space-y-3">
          {items.map((item) => {
            const isBusy = busyId === item.id;
            return (
              <li
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-hairline bg-surface p-5"
              >
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-full bg-saffron-soft px-3 py-0.5 font-mono text-xs font-bold text-saffron tabular-nums">
                      {item.votes}{" "}
                      {item.votes === 1
                        ? t("missingApis.voteSingular")
                        : t("missingApis.votePlural")}
                    </span>
                    <span
                      className={`rounded-md px-2 py-0.5 text-[11px] font-semibold ${
                        item.status === "fulfilled"
                          ? "bg-emeraldProof-soft text-emeraldProof"
                          : "border border-hairline bg-canvas text-stone"
                      }`}
                    >
                      {translateStatus(t, item.status)}
                    </span>
                  </div>
                  <h2 className="text-base font-bold text-ink">{item.query_text}</h2>
                  {item.fulfilled_api_slug && (
                    <Link
                      to={`/apis/${item.fulfilled_api_slug}`}
                      className="inline-flex text-xs font-semibold text-cobalt hover:underline"
                    >
                      {t("missingApis.fulfilledBy", {
                        name: item.fulfilled_api_name ?? item.fulfilled_api_slug,
                      })}{" "}
                      →
                    </Link>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {user ? (
                    <button
                      type="button"
                      disabled={isBusy || item.user_has_voted}
                      onClick={() => handleVote(item.id)}
                      className={`inline-flex min-h-[38px] items-center gap-1.5 rounded-xl px-4 py-1.5 text-xs font-semibold ${
                        item.user_has_voted
                          ? "border border-emeraldProof/30 bg-emeraldProof-soft text-emeraldProof"
                          : "border border-cobalt/30 bg-cobalt-soft text-cobalt hover:bg-cobalt hover:text-white"
                      } disabled:opacity-70`}
                    >
                      <ThumbsUp className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>
                        {item.user_has_voted
                          ? t("missingApis.votedBadge")
                          : t("missingApis.upvoteButton")}
                      </span>
                    </button>
                  ) : (
                    <Link
                      to="/auth"
                      state={{ from: "/missing-apis" }}
                      className="inline-flex min-h-[38px] items-center rounded-xl border border-hairline bg-canvas px-3.5 py-1.5 text-xs font-semibold text-cobalt hover:underline"
                    >
                      {t("missingApis.signInToVote")}
                    </Link>
                  )}

                  {user?.role === "admin" && item.status === "open" && (
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => handleFulfill(item.id)}
                      className="inline-flex min-h-[38px] items-center gap-1.5 rounded-xl bg-emeraldProof px-3.5 py-1.5 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-50"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>{t("missingApis.fulfillButton")}</span>
                    </button>
                  )}
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
