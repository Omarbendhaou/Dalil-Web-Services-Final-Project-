import { Check, ExternalLink, Shield, Users, X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ErrorBanner, SuccessBanner } from "../components/StateBlocks";
import { useAuth } from "../context/AuthContext";
import { translateCategory, translateFormat, translateStatus, useTranslation } from "../i18n";
import { ApiRequestError, dalilApi, isSafeHttpUrl } from "../lib/apiClient";
import type { ApiEntry, ApiStatus, User, UserRole } from "../types/api";

export function AdminPage() {
  const { user, loading: authLoading } = useAuth();
  const { t } = useTranslation();
  const [section, setSection] = useState<"moderation" | "users">("moderation");
  const [statusFilter, setStatusFilter] = useState<ApiStatus>("pending");
  const [items, setItems] = useState<ApiEntry[]>([]);
  const [users, setUsers] = useState<User[]>([]);
  const [usersPage, setUsersPage] = useState(1);
  const [usersTotalPages, setUsersTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busySlug, setBusySlug] = useState<string | null>(null);
  const [busyUserId, setBusyUserId] = useState<string | null>(null);

  const loadQueue = useCallback(async () => {
    if (authLoading) {
      return;
    }
    if (!user || user.role !== "admin") {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      if (section === "users") {
        const res = await dalilApi.listAdminUsers(usersPage, 20);
        setUsers(res.items);
        setUsersTotalPages(Math.max(1, res.total_pages ?? 1));
      } else {
        const res = await dalilApi.listApis({ status: statusFilter, pageSize: 50 });
        setItems(res.items);
      }
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setLoading(false);
    }
  }, [authLoading, user, section, statusFilter, usersPage, t]);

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

  const handleRoleChange = async (targetUser: User, nextRole: UserRole) => {
    setBusyUserId(targetUser.id);
    setError(null);
    setNotice(null);
    try {
      const updated = await dalilApi.updateUserRole(targetUser.id, nextRole);
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
      setNotice(
        t("admin.userUpdatedNotice", {
          email: updated.email,
          role: updated.role,
          status: updated.is_active
            ? t("admin.statusActive")
            : t("admin.statusSuspended"),
        })
      );
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setBusyUserId(null);
    }
  };

  const handleStatusToggle = async (targetUser: User) => {
    setBusyUserId(targetUser.id);
    setError(null);
    setNotice(null);
    try {
      const updated = await dalilApi.updateUserStatus(
        targetUser.id,
        !targetUser.is_active
      );
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
      setNotice(
        t("admin.userUpdatedNotice", {
          email: updated.email,
          role: updated.role,
          status: updated.is_active
            ? t("admin.statusActive")
            : t("admin.statusSuspended"),
        })
      );
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setBusyUserId(null);
    }
  };

  return (
    <div className="space-y-6">
      <section className="rounded-3xl border border-hairline bg-surface p-6 sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-ink sm:text-3xl">
              {t("admin.title")}
            </h1>
            <p className="mt-2 text-sm text-stone">{t("admin.subtitle")}</p>
          </div>
          <div role="tablist" aria-label="Admin sections" className="flex gap-2">
            <button
              type="button"
              role="tab"
              aria-selected={section === "moderation"}
              onClick={() => {
                setSection("moderation");
                setNotice(null);
              }}
              className={`inline-flex min-h-[38px] items-center gap-1.5 rounded-xl px-4 py-1.5 text-xs font-semibold transition-colors ${
                section === "moderation"
                  ? "bg-cobalt text-white"
                  : "border border-hairline bg-canvas text-stone hover:text-ink"
              }`}
            >
              <Shield className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{t("admin.tabModeration")}</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={section === "users"}
              onClick={() => {
                setSection("users");
                setNotice(null);
              }}
              className={`inline-flex min-h-[38px] items-center gap-1.5 rounded-xl px-4 py-1.5 text-xs font-semibold transition-colors ${
                section === "users"
                  ? "bg-cobalt text-white"
                  : "border border-hairline bg-canvas text-stone hover:text-ink"
              }`}
            >
              <Users className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{t("admin.tabUsers")}</span>
            </button>
          </div>
        </div>

        {section === "moderation" && (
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
        )}
      </section>

      {notice && <SuccessBanner message={notice} />}
      {error && <ErrorBanner message={error} onRetry={loadQueue} />}

      {loading ? (
        <div
          role="status"
          aria-busy="true"
          className="rounded-2xl border border-hairline bg-surface p-6 text-sm text-stone"
        >
          {section === "users" ? t("admin.loadingUsers") : t("admin.loadingQueue")}
        </div>
      ) : section === "users" ? (
        users.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-hairline bg-surface p-10 text-center text-sm text-stone">
            {t("admin.usersEmpty")}
          </div>
        ) : (
          <div className="space-y-3">
            {users.map((acct) => {
              const isSelf = acct.id === user.id;
              const isBusy = busyUserId === acct.id;
              return (
                <article
                  key={acct.id}
                  className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-hairline bg-surface p-5"
                >
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="font-mono text-sm font-bold text-ink">
                        {acct.email}
                      </h2>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                          acct.is_active
                            ? "bg-emeraldProof-soft text-emeraldProof"
                            : "bg-terracotta-soft text-terracotta"
                        }`}
                      >
                        {acct.is_active
                          ? t("admin.statusActive")
                          : t("admin.statusSuspended")}
                      </span>
                      <span className="rounded border border-hairline bg-canvas px-2 py-0.5 font-mono text-[11px] text-stone">
                        {acct.oauth_provider}
                      </span>
                    </div>
                    {acct.full_name && (
                      <p className="text-xs text-stone">{acct.full_name}</p>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-2.5">
                    <label
                      htmlFor={`admin-role-${acct.id}`}
                      className="text-xs font-semibold text-stone"
                    >
                      {t("admin.roleLabel")}
                    </label>
                    <select
                      id={`admin-role-${acct.id}`}
                      disabled={isSelf || isBusy}
                      value={acct.role}
                      onChange={(e) =>
                        void handleRoleChange(acct, e.target.value as UserRole)
                      }
                      className="min-h-[38px] rounded-xl border border-hairline bg-canvas px-3 py-1 text-xs font-semibold text-ink disabled:opacity-50"
                    >
                      <option value="visitor">visitor</option>
                      <option value="provider">provider</option>
                      <option value="admin">admin</option>
                    </select>

                    <button
                      type="button"
                      disabled={isSelf || isBusy}
                      onClick={() => void handleStatusToggle(acct)}
                      className={`min-h-[38px] rounded-xl px-3.5 py-1.5 text-xs font-semibold disabled:opacity-50 ${
                        acct.is_active
                          ? "border border-terracotta/40 bg-terracotta-soft text-terracotta hover:bg-terracotta hover:text-white"
                          : "bg-emeraldProof text-white hover:opacity-90"
                      }`}
                    >
                      {acct.is_active
                        ? t("admin.suspendButton")
                        : t("admin.activateButton")}
                    </button>
                  </div>
                </article>
              );
            })}

            {usersTotalPages > 1 && (
              <nav
                aria-label="Admin users pagination"
                className="flex items-center justify-between rounded-2xl border border-hairline bg-surface px-4 py-3"
              >
                <button
                  type="button"
                  disabled={usersPage <= 1}
                  onClick={() => setUsersPage((prev) => Math.max(1, prev - 1))}
                  className="min-h-[38px] rounded-lg border border-hairline bg-canvas px-4 py-1.5 text-xs font-semibold text-ink disabled:opacity-40"
                >
                  {t("catalog.previousPage")}
                </button>
                <span className="font-mono text-xs text-stone tabular-nums">
                  {t("catalog.pageSummary", {
                    page: usersPage,
                    totalPages: usersTotalPages,
                  })}
                </span>
                <button
                  type="button"
                  disabled={usersPage >= usersTotalPages}
                  onClick={() =>
                    setUsersPage((prev) => Math.min(usersTotalPages, prev + 1))
                  }
                  className="min-h-[38px] rounded-lg border border-hairline bg-canvas px-4 py-1.5 text-xs font-semibold text-ink disabled:opacity-40"
                >
                  {t("catalog.nextPage")}
                </button>
              </nav>
            )}
          </div>
        )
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
