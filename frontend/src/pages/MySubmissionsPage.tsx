import { ExternalLink, FolderKanban, Pencil, PlusCircle, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ErrorBanner, SuccessBanner } from "../components/StateBlocks";
import { useAuth } from "../context/AuthContext";
import { translateCategory, translateStatus, useTranslation } from "../i18n";
import { ApiRequestError, dalilApi, isSafeHttpUrl } from "../lib/apiClient";
import type { ApiEntry, ApiStatus } from "../types/api";

export function MySubmissionsPage() {
  const { user } = useAuth();
  const { t } = useTranslation();

  const [statusFilter, setStatusFilter] = useState<ApiStatus | "all">("all");
  const [items, setItems] = useState<ApiEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [confirmSlug, setConfirmSlug] = useState<string | null>(null);
  const [busySlug, setBusySlug] = useState<string | null>(null);

  const loadMine = useCallback(async () => {
    if (!user) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await dalilApi.listApis({
        mine: true,
        status: statusFilter,
        pageSize: 50,
      });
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
    void loadMine();
  }, [loadMine]);

  if (!user) {
    return (
      <div className="mx-auto max-w-xl rounded-3xl border border-hairline bg-surface p-8 text-center">
        <h1 className="text-2xl font-bold text-ink">
          {t("submissions.signInRequiredTitle")}
        </h1>
        <p className="mt-2 text-sm text-stone">
          {t("submissions.signInRequiredBody")}
        </p>
        <Link
          to="/auth"
          state={{ from: "/my-submissions" }}
          className="mt-5 inline-flex min-h-[42px] items-center rounded-xl bg-cobalt px-5 py-2.5 text-sm font-semibold text-white hover:bg-cobalt-hover"
        >
          {t("publish.goToSignIn")}
        </Link>
      </div>
    );
  }

  const handleDelete = async (entry: ApiEntry) => {
    setBusySlug(entry.slug);
    setError(null);
    setNotice(null);
    try {
      await dalilApi.deleteApi(entry.slug);
      setConfirmSlug(null);
      setNotice(t("submissions.deletedNotice", { name: entry.name }));
      await loadMine();
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setBusySlug(null);
    }
  };

  const statusBadgeClass = (st: ApiStatus) => {
    if (st === "approved") {
      return "bg-emeraldProof-soft text-emeraldProof border-emeraldProof/30";
    }
    if (st === "rejected") {
      return "bg-terracotta-soft text-terracotta border-terracotta/30";
    }
    return "bg-saffron-soft text-saffron border-saffron/30";
  };

  return (
    <div className="space-y-6">
      <section className="rounded-3xl border border-hairline bg-surface p-6 sm:p-8 space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="flex items-center gap-2 text-2xl font-bold text-ink sm:text-3xl">
              <FolderKanban className="h-6 w-6 text-cobalt" aria-hidden="true" />
              <span>{t("submissions.title")}</span>
            </h1>
            <p className="mt-2 text-sm text-stone">{t("submissions.subtitle")}</p>
          </div>
          <Link
            to="/publish"
            className="inline-flex min-h-[40px] items-center gap-1.5 rounded-xl bg-cobalt px-4 py-2 text-xs font-semibold text-white hover:bg-cobalt-hover"
          >
            <PlusCircle className="h-4 w-4" aria-hidden="true" />
            <span>{t("submissions.publishCta")}</span>
          </Link>
        </div>

        <div
          role="tablist"
          aria-label={t("submissions.title")}
          className="flex flex-wrap gap-2"
        >
          {(
            [
              { id: "all", label: t("submissions.tabAll") },
              { id: "pending", label: t("submissions.tabPending") },
              { id: "approved", label: t("submissions.tabApproved") },
              { id: "rejected", label: t("submissions.tabRejected") },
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
      {error && <ErrorBanner message={error} onRetry={loadMine} />}

      {loading ? (
        <div
          role="status"
          aria-busy="true"
          className="rounded-2xl border border-hairline bg-surface p-6 text-sm text-stone"
        >
          {t("submissions.loading")}
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-hairline bg-surface p-10 text-center space-y-4">
          <p className="text-sm text-stone">{t("submissions.empty")}</p>
          <Link
            to="/publish"
            className="inline-flex min-h-[40px] items-center gap-1.5 rounded-xl bg-cobalt px-4 py-2 text-xs font-semibold text-white hover:bg-cobalt-hover"
          >
            <PlusCircle className="h-4 w-4" aria-hidden="true" />
            <span>{t("submissions.publishCta")}</span>
          </Link>
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((item) => {
            const safeUrl = isSafeHttpUrl(item.definition_url)
              ? item.definition_url
              : null;
            const isBusy = busySlug === item.slug;
            const isConfirming = confirmSlug === item.slug;
            return (
              <article
                key={item.id}
                className="flex flex-col justify-between gap-4 rounded-2xl border border-hairline bg-surface p-5 lg:flex-row lg:items-start"
              >
                <div className="min-w-0 flex-1 space-y-2">
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <span
                      className={`rounded border px-2.5 py-0.5 font-semibold ${statusBadgeClass(
                        item.status
                      )}`}
                    >
                      {translateStatus(t, item.status)}
                    </span>
                    <span className="rounded border border-hairline bg-canvas px-2 py-0.5 text-ink">
                      {translateCategory(t, item.category)}
                    </span>
                    <span
                      dir="ltr"
                      className="rounded border border-hairline bg-canvas px-2 py-0.5 font-mono text-stone"
                    >
                      {item.definition_format}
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

                  <p className="line-clamp-2 text-sm text-stone">
                    {item.description}
                  </p>

                  {safeUrl && (
                    <a
                      href={safeUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      dir="ltr"
                      className="inline-flex items-center gap-1 break-all text-start font-mono text-xs text-cobalt hover:underline"
                    >
                      <span>{safeUrl}</span>
                      <ExternalLink className="h-3 w-3 shrink-0" aria-hidden="true" />
                    </a>
                  )}
                </div>

                <div className="flex shrink-0 flex-wrap items-center gap-2">
                  <Link
                    to={`/apis/${item.slug}?edit=1`}
                    className="inline-flex min-h-[38px] items-center gap-1.5 rounded-xl border border-hairline bg-canvas px-3.5 py-1.5 text-xs font-semibold text-ink hover:bg-hairline/40"
                  >
                    <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>{t("submissions.editButton")}</span>
                  </Link>

                  {isConfirming ? (
                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => handleDelete(item)}
                        className="inline-flex min-h-[38px] items-center gap-1.5 rounded-xl bg-terracotta px-3.5 py-1.5 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-50"
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>
                          {isBusy
                            ? t("detail.deleting")
                            : t("submissions.confirmDeleteButton")}
                        </span>
                      </button>
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => setConfirmSlug(null)}
                        className="min-h-[38px] rounded-xl border border-hairline bg-canvas px-3 py-1.5 text-xs font-semibold text-stone hover:text-ink"
                      >
                        {t("submissions.cancelButton")}
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setConfirmSlug(item.slug)}
                      className="inline-flex min-h-[38px] items-center gap-1.5 rounded-xl border border-terracotta/40 bg-terracotta-soft px-3.5 py-1.5 text-xs font-semibold text-terracotta hover:bg-terracotta hover:text-white"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>{t("submissions.deleteButton")}</span>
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
