import { Check, ExternalLink, X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ErrorBanner, SuccessBanner } from "../components/StateBlocks";
import { useAuth } from "../context/AuthContext";
import { translateCategory, translateFormat, translateStatus, useTranslation } from "../i18n";
import { ApiRequestError, dalilApi, isSafeHttpUrl } from "../lib/apiClient";
import type { ApiEntry, ApiStatus } from "../types/api";

export function AdminPage() {
  const { user } = useAuth();
  const { t } = useTranslation();
  const [statusFilter, setStatusFilter] = useState<ApiStatus>("pending");
  const [items, setItems] = useState<ApiEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busySlug, setBusySlug] = useState<string | null>(null);

  const loadQueue = useCallback(async () => {
    if (!user || user.role !== "admin") {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await dalilApi.listApis({ status: statusFilter, pageSize: 50 });
      setItems(res.items);
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setLoading(false);
    }
  }, [user, statusFilter, t]);

  useEffect(() => {
    void loadQueue();
  }, [loadQueue]);

  if (!user || user.role !== "admin") {
    return (
      <div className="mx-auto max-w-xl rounded-3xl border border-hairline bg-surface p-8 text-center">
        <h1 className="text-2xl font-bold text-ink">
          {t("admin.forbiddenTitle")}
        </h1>
        <p className="mt-2 text-sm text-stone">{t("admin.forbiddenBody")}</p>
      </div>
    );
  }

  const handleModerate = async (
    slug: string,
    decision: "approved" | "rejected"
  ) => {
    setBusySlug(slug);
    setError(null);
    setNotice(null);
    try {
      const updated = await dalilApi.moderateApi(slug, decision);
      setNotice(
        t("admin.moderatedNotice", {
          name: updated.name,
          status: translateStatus(t, updated.status),
        })
      );
      await loadQueue();
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setBusySlug(null);
    }
  };

  return (
    <div className="space-y-6">
      <section className="rounded-3xl border border-hairline bg-surface p-6 sm:p-8">
        <h1 className="text-2xl font-bold text-ink sm:text-3xl">
          {t("admin.title")}
        </h1>
        <p className="mt-2 text-sm text-stone">{t("admin.subtitle")}</p>

        <div
          role="tablist"
          aria-label="Moderation status filter"
          className="mt-5 flex flex-wrap gap-2"
        >
          {(
            [
              { id: "pending", label: t("admin.tabPending") },
              { id: "approved", label: t("admin.tabApproved") },
              { id: "rejected", label: t("admin.tabRejected") },
            ] as const
          ).map((tab) => (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={statusFilter === tab.id}
              onClick={() => {
                setStatusFilter(tab.id);
                setNotice(null);
              }}
              className={`min-h-[38px] rounded-xl px-4 py-1.5 text-xs font-semibold transition-colors ${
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
      {error && <ErrorBanner message={error} onRetry={loadQueue} />}

      {loading ? (
        <div
          role="status"
          aria-busy="true"
          className="rounded-2xl border border-hairline bg-surface p-6 text-sm text-stone"
        >
          {t("admin.loadingQueue")}
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-hairline bg-surface p-10 text-center text-sm text-stone">
          {t("admin.emptyQueue", { status: translateStatus(t, statusFilter) })}
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((item) => {
            const safeUrl = isSafeHttpUrl(item.definition_url)
              ? item.definition_url
              : null;
            const isBusy = busySlug === item.slug;
            return (
              <article
                key={item.id}
                className="flex flex-col justify-between gap-4 rounded-2xl border border-hairline bg-surface p-5 lg:flex-row lg:items-start"
              >
                <div className="min-w-0 flex-1 space-y-2">
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <span className="rounded bg-canvas px-2 py-0.5 font-semibold text-stone border border-hairline">
                      {translateStatus(t, item.status)}
                    </span>
                    <span className="rounded bg-canvas px-2 py-0.5 text-ink border border-hairline">
                      {translateCategory(t, item.category)}
                    </span>
                    <span className="rounded bg-canvas px-2 py-0.5 text-stone border border-hairline">
                      {translateFormat(t, item.definition_format)}
                    </span>
                  </div>

                  <h2 className="text-lg font-bold text-ink">
                    <Link
                      to={`/apis/${item.slug}`}
                      className="hover:text-cobalt hover:underline"
                    >
                      {item.name}
                    </Link>
                  </h2>

                  <p className="text-sm text-stone">{item.description}</p>

                  {safeUrl && (
                    <a
                      href={safeUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 break-all font-mono text-xs text-cobalt hover:underline"
                    >
                      <span>{safeUrl}</span>
                      <ExternalLink className="h-3 w-3 shrink-0" aria-hidden="true" />
                    </a>
                  )}
                </div>

                <div className="flex shrink-0 flex-wrap gap-2">
                  {item.status !== "approved" && (
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => handleModerate(item.slug, "approved")}
                      className="inline-flex min-h-[40px] items-center gap-1.5 rounded-xl bg-emeraldProof px-4 py-2 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-50"
                    >
                      <Check className="h-4 w-4" aria-hidden="true" />
                      <span>
                        {isBusy ? t("admin.moderating") : t("admin.approveButton")}
                      </span>
                    </button>
                  )}
                  {item.status !== "rejected" && (
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => handleModerate(item.slug, "rejected")}
                      className="inline-flex min-h-[40px] items-center gap-1.5 rounded-xl border border-terracotta/40 bg-terracotta-soft px-4 py-2 text-xs font-semibold text-terracotta hover:bg-terracotta hover:text-white disabled:opacity-50"
                    >
                      <X className="h-4 w-4" aria-hidden="true" />
                      <span>
                        {isBusy ? t("admin.moderating") : t("admin.rejectButton")}
                      </span>
                    </button>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
