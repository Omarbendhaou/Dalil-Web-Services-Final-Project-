import {
  Activity,
  ArrowLeft,
  ExternalLink,
  GitBranch,
  MessageSquareText,
  Pencil,
  RefreshCw,
  Star,
  Trash2,
} from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { DebugAssistantCard } from "../components/DebugAssistantCard";
import { McpSetupCard } from "../components/McpSetupCard";
import { ProofBadge } from "../components/ProofBadge";
import { RatingBadge } from "../components/RatingBadge";
import { RestDoctorCard } from "../components/RestDoctorCard";
import { SnippetBox } from "../components/SnippetBox";
import { ErrorBanner, SuccessBanner } from "../components/StateBlocks";
import { useAuth } from "../context/AuthContext";
import {
  translateAuthMethod,
  translateCategory,
  translateEnvironment,
  translateFormat,
  translatePlatform,
  translateProofResultKind,
  translateStatus,
  useTranslation,
} from "../i18n";
import { ApiRequestError, dalilApi, isHttpsUrl, isSafeHttpUrl } from "../lib/apiClient";
import { localizeGithubProves, localizeProofTested } from "../lib/localizeDetails";
import { formatUtcTimestamp, formatWindowDuration } from "../lib/proofFormat";
import type {
  ApiEntry,
  ApiEnvironment,
  ApiPlatform,
  AskApiResponse,
  AuthMethod,
  CheckEntry,
  DefinitionFormat,
  FilterMetadata,
  RatingEntry,
  TimeWindow,
} from "../types/api";

export function ApiDetailPage() {
  const { slug = "" } = useParams<{ slug: string }>();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const { lang, t } = useTranslation();

  const [api, setApi] = useState<ApiEntry | null>(null);
  const [checks, setChecks] = useState<CheckEntry[]>([]);
  const [checkCount, setCheckCount] = useState(0);
  const [checksPage, setChecksPage] = useState(1);
  const [checksTotalPages, setChecksTotalPages] = useState(1);
  const [timeWindow, setTimeWindow] = useState<TimeWindow | null>(null);
  const [ratings, setRatings] = useState<RatingEntry[]>([]);
  const [ratingsPage, setRatingsPage] = useState(1);
  const [ratingsTotalPages, setRatingsTotalPages] = useState(1);
  const [myRating, setMyRating] = useState<RatingEntry | null>(null);
  const userId = user?.id ?? null;
  const [confirmDeleteRating, setConfirmDeleteRating] = useState(false);
  const [meta, setMeta] = useState<FilterMetadata | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [checkingLive, setCheckingLive] = useState(false);
  const [checkError, setCheckError] = useState<string | null>(null);

  const [ratingScore, setRatingScore] = useState(5);
  const [ratingComment, setRatingComment] = useState("");
  const [ratingSubmitting, setRatingSubmitting] = useState(false);
  const [ratingError, setRatingError] = useState<string | null>(null);
  const [ratingSuccess, setRatingSuccess] = useState<string | null>(null);

  const [editing, setEditing] = useState(false);
  const [editSaving, setEditSaving] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [editError, setEditError] = useState<string | null>(null);
  const [editSuccess, setEditSuccess] = useState<string | null>(null);
  const [editName, setEditName] = useState("");
  const [editDefUrl, setEditDefUrl] = useState("");
  const [editBaseUrl, setEditBaseUrl] = useState("");
  const [editFormat, setEditFormat] = useState<DefinitionFormat>("openapi");
  const [editCategory, setEditCategory] = useState("");
  const [editPlatform, setEditPlatform] = useState<ApiPlatform>("all");
  const [editEnvironment, setEditEnvironment] =
    useState<ApiEnvironment>("production");
  const [editAuthMethod, setEditAuthMethod] = useState<AuthMethod>("none");
  const [editTags, setEditTags] = useState("");
  const [editGithubRepo, setEditGithubRepo] = useState("");
  const [editDescription, setEditDescription] = useState("");

  const [askQuestion, setAskQuestion] = useState("");
  const [askLoading, setAskLoading] = useState(false);
  const [askError, setAskError] = useState<string | null>(null);
  const [askResult, setAskResult] = useState<AskApiResponse | null>(null);

  const populateEditForm = useCallback((entry: ApiEntry) => {
    setEditName(entry.name);
    setEditDefUrl(entry.definition_url);
    setEditBaseUrl(entry.base_url);
    setEditFormat(entry.definition_format);
    setEditCategory(entry.category);
    setEditPlatform(entry.platform);
    setEditEnvironment(entry.environment);
    setEditAuthMethod(entry.auth_method);
    setEditTags(entry.tags.join(", "));
    setEditGithubRepo(entry.github_repo ?? "");
    setEditDescription(entry.description);
  }, []);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [detailRes, checksRes, ratingsRes] = await Promise.all([
        dalilApi.getApiDetail(slug),
        dalilApi.listChecks(slug, checksPage),
        dalilApi.listRatings(slug, ratingsPage),
      ]);
      setApi(detailRes);
      populateEditForm(detailRes);
      setChecks(checksRes.items);
      setCheckCount(checksRes.check_count);
      setChecksTotalPages(Math.max(1, checksRes.total_pages || 1));
      setTimeWindow(checksRes.time_window);
      setRatings(ratingsRes.items);
      setRatingsTotalPages(Math.max(1, ratingsRes.total_pages || 1));
      const mine =
        ratingsRes.my_rating ??
        (userId ? ratingsRes.items.find((r) => r.user_id === userId) ?? null : null);
      setMyRating(mine);
      if (mine) {
        setRatingScore(mine.score);
        setRatingComment(mine.comment ?? "");
      }
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setLoading(false);
    }
  }, [slug, checksPage, ratingsPage, populateEditForm, t, userId]);

  useEffect(() => {
    void loadAll();
    dalilApi
      .getFilterMeta()
      .then(setMeta)
      .catch(() => { });
  }, [loadAll]);

  const canManage =
    Boolean(user && api) &&
    (user!.role === "admin" || user!.id === api!.owner_id);

  useEffect(() => {
    if (canManage && searchParams.get("edit") === "1") {
      setEditing(true);
    }
  }, [canManage, searchParams]);
  const canRate =
    Boolean(user && api) &&
    api!.status === "approved" &&
    user!.id !== api!.owner_id;

  const handleRunProofCheck = async () => {
    if (!api) return;
    setCheckingLive(true);
    setCheckError(null);
    try {
      await dalilApi.triggerCheck(api.slug);
      await loadAll();
    } catch (err) {
      setCheckError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setCheckingLive(false);
    }
  };

  const handleRateSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!api) return;
    setRatingSubmitting(true);
    setRatingError(null);
    setRatingSuccess(null);
    try {
      if (myRating) {
        await dalilApi.updateMyRating(api.slug, ratingScore, ratingComment);
        setRatingSuccess(t("detail.ratingUpdated"));
      } else {
        await dalilApi.createRating(api.slug, ratingScore, ratingComment);
        setRatingComment("");
        setRatingSuccess(t("detail.rateSuccess"));
      }
      await loadAll();
    } catch (err) {
      setRatingError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setRatingSubmitting(false);
    }
  };

  const handleDeleteMyRating = async () => {
    if (!api || !myRating) return;
    setRatingSubmitting(true);
    setRatingError(null);
    setRatingSuccess(null);
    try {
      await dalilApi.deleteMyRating(api.slug);
      setMyRating(null);
      setRatingScore(5);
      setRatingComment("");
      setConfirmDeleteRating(false);
      setRatingSuccess(t("detail.ratingDeleted"));
      await loadAll();
    } catch (err) {
      setRatingError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setRatingSubmitting(false);
    }
  };

  const handleEditSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!api) return;
    setEditError(null);
    setEditSuccess(null);

    if (
      !isHttpsUrl(editDefUrl.trim()) ||
      (editBaseUrl.trim() && !isHttpsUrl(editBaseUrl.trim()))
    ) {
      setEditError(t("publish.httpsRequiredError"));
      return;
    }
    if (editDescription.trim().length < 150) {
      setEditError(t("publish.shortDescriptionError"));
      return;
    }

    setEditSaving(true);
    try {
      const parsedTags = editTags
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean);
      const updated = await dalilApi.updateApi(api.slug, {
        name: editName.trim(),
        definition_url: editDefUrl.trim(),
        base_url: editBaseUrl.trim() || null,
        definition_format: editFormat,
        category: editCategory,
        platform: editPlatform,
        environment: editEnvironment,
        auth_method: editAuthMethod,
        tags: parsedTags,
        github_repo: editGithubRepo.trim() || null,
        description: editDescription.trim(),
      });
      setApi(updated);
      populateEditForm(updated);
      setEditing(false);
      setEditSuccess(
        t("detail.ownerEditSuccess", { status: translateStatus(t, updated.status) })
      );
    } catch (err) {
      setEditError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setEditSaving(false);
    }
  };

  const handleDeleteApi = async () => {
    if (!api) return;
    setDeleting(true);
    setEditError(null);
    try {
      await dalilApi.deleteApi(api.slug);
      navigate("/my-submissions", { replace: true });
    } catch (err) {
      setEditError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
      setDeleting(false);
    }
  };

  const handleAskSubmit = async (questionText: string) => {
    if (!api || !questionText.trim()) return;
    setAskLoading(true);
    setAskError(null);
    try {
      const res = await dalilApi.askAboutApi(api.slug, questionText);
      setAskResult(res);
    } catch (err) {
      setAskError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setAskLoading(false);
    }
  };

  if (loading) {
    return (
      <div
        role="status"
        aria-busy="true"
        className="space-y-4 rounded-2xl border border-hairline bg-surface p-8"
      >
        <p className="text-sm font-medium text-stone">{t("detail.loadingLabel")}</p>
        <div className="h-8 w-1/2 animate-pulse rounded bg-hairline/70" />
        <div className="h-24 w-full animate-pulse rounded bg-hairline/50" />
      </div>
    );
  }

  if (error || !api) {
    return (
      <div className="space-y-4">
        <Link
          to="/"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-cobalt hover:underline"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          <span>{t("detail.backToCatalog")}</span>
        </Link>
        <ErrorBanner
          message={error || t("errors.unexpected")}
          onRetry={loadAll}
        />
      </div>
    );
  }

  const windowLabel = formatWindowDuration(timeWindow);
  const safeDefinitionUrl = isSafeHttpUrl(api.definition_url)
    ? api.definition_url
    : null;
  const safeBaseUrl = isSafeHttpUrl(api.base_url) ? api.base_url : null;
  const ghActivity = api.github_activity;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-cobalt hover:underline"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          <span>{t("detail.backToCatalog")}</span>
        </Link>

        {canManage && (
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => {
                setEditing((prev) => !prev);
                setEditError(null);
              }}
              className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg border border-hairline bg-surface px-3.5 py-1.5 text-xs font-semibold text-ink hover:bg-canvas"
            >
              <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
              <span>
                {editing ? t("detail.cancelEditButton") : t("detail.editApiButton")}
              </span>
            </button>

            {confirmDelete ? (
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={deleting}
                  onClick={handleDeleteApi}
                  className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg bg-terracotta px-3.5 py-1.5 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-50"
                >
                  <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>
                    {deleting ? t("detail.deleting") : t("detail.confirmDeleteButton")}
                  </span>
                </button>
                <button
                  type="button"
                  disabled={deleting}
                  onClick={() => setConfirmDelete(false)}
                  className="min-h-[38px] rounded-lg border border-hairline bg-surface px-3 py-1.5 text-xs font-semibold text-stone hover:text-ink"
                >
                  {t("submissions.cancelButton")}
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setConfirmDelete(true)}
                className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg border border-terracotta/40 bg-terracotta-soft px-3.5 py-1.5 text-xs font-semibold text-terracotta hover:bg-terracotta hover:text-white"
              >
                <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                <span>{t("detail.deleteButton")}</span>
              </button>
            )}
          </div>
        )}
      </div>

      {api.status !== "approved" && (
        <div className="rounded-2xl border border-saffron/30 bg-saffron-soft px-4 py-3 text-sm font-medium text-saffron">
          {api.status === "rejected"
            ? t("detail.rejectedReviewNotice")
            : t("detail.pendingReviewNotice")}
        </div>
      )}

      {editSuccess && <SuccessBanner message={editSuccess} />}

      {/* Owner Edit Panel */}
      {editing && canManage && (
        <form
          onSubmit={handleEditSubmit}
          className="space-y-4 rounded-2xl border border-cobalt/30 bg-surface p-6"
        >
          <div className="rounded-xl bg-saffron-soft px-3.5 py-2.5 text-xs font-medium text-saffron">
            {t("detail.ownerEditWarning")}
          </div>
          {editError && <ErrorBanner message={editError} />}

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="edit-name" className="block text-xs font-semibold text-ink">
                {t("publish.nameLabel")}
              </label>
              <input
                id="edit-name"
                required
                value={editName}
                onChange={(e) => setEditName(e.target.value)}
                className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="edit-category" className="block text-xs font-semibold text-ink">
                {t("publish.categoryLabel")}
              </label>
              <select
                id="edit-category"
                value={editCategory}
                onChange={(e) => setEditCategory(e.target.value)}
                className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-sm"
              >
                {(meta?.categories ?? [editCategory]).map((cat) => (
                  <option key={cat} value={cat}>
                    {translateCategory(t, cat)}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="edit-def-url" className="block text-xs font-semibold text-ink">
                {t("publish.definitionUrlLabel")}
              </label>
              <input
                id="edit-def-url"
                type="url"
                required
                value={editDefUrl}
                onChange={(e) => setEditDefUrl(e.target.value)}
                className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="edit-base-url" className="block text-xs font-semibold text-ink">
                {t("publish.baseUrlLabel")}
              </label>
              <input
                id="edit-base-url"
                type="url"
                value={editBaseUrl}
                onChange={(e) => setEditBaseUrl(e.target.value)}
                className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="edit-format" className="block text-xs font-semibold text-ink">
                {t("publish.definitionFormatLabel")}
              </label>
              <select
                id="edit-format"
                value={editFormat}
                onChange={(e) => setEditFormat(e.target.value as DefinitionFormat)}
                className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-sm"
              >
                {(meta?.definition_formats ?? [editFormat]).map((fmt) => (
                  <option key={fmt} value={fmt}>
                    {translateFormat(t, fmt)}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="edit-tags" className="block text-xs font-semibold text-ink">
                {t("publish.tagsLabel")}
              </label>
              <input
                id="edit-tags"
                value={editTags}
                onChange={(e) => setEditTags(e.target.value)}
                className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="edit-platform" className="block text-xs font-semibold text-ink">
                {t("publish.platformLabel")}
              </label>
              <select
                id="edit-platform"
                value={editPlatform}
                onChange={(e) => setEditPlatform(e.target.value as ApiPlatform)}
                className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-sm"
              >
                {(meta?.platforms ?? [editPlatform]).map((p) => (
                  <option key={p} value={p}>
                    {translatePlatform(t, p)}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="edit-env" className="block text-xs font-semibold text-ink">
                {t("publish.environmentLabel")}
              </label>
              <select
                id="edit-env"
                value={editEnvironment}
                onChange={(e) => setEditEnvironment(e.target.value as ApiEnvironment)}
                className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-sm"
              >
                {(meta?.environments ?? [editEnvironment]).map((env) => (
                  <option key={env} value={env}>
                    {translateEnvironment(t, env)}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="edit-auth" className="block text-xs font-semibold text-ink">
                {t("publish.authMethodLabel")}
              </label>
              <select
                id="edit-auth"
                value={editAuthMethod}
                onChange={(e) => setEditAuthMethod(e.target.value as AuthMethod)}
                className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-sm"
              >
                {(meta?.auth_methods ?? [editAuthMethod]).map((m) => (
                  <option key={m} value={m}>
                    {translateAuthMethod(t, m)}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="edit-gh" className="block text-xs font-semibold text-ink">
                {t("publish.githubRepoLabel")}
              </label>
              <input
                id="edit-gh"
                value={editGithubRepo}
                onChange={(e) => setEditGithubRepo(e.target.value)}
                className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div>
            <label htmlFor="edit-desc" className="block text-xs font-semibold text-ink">
              {t("publish.descriptionLabel")} ({editDescription.trim().length} chars)
            </label>
            <textarea
              id="edit-desc"
              rows={4}
              required
              minLength={150}
              value={editDescription}
              onChange={(e) => setEditDescription(e.target.value)}
              className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-sm"
            />
          </div>

          <div className="flex justify-end gap-2">
            <button
              type="submit"
              disabled={editSaving}
              className="min-h-[40px] rounded-xl bg-cobalt px-5 py-2 text-xs font-semibold text-white hover:bg-cobalt-hover disabled:opacity-50"
            >
              {editSaving ? t("publish.submitting") : t("detail.saveEditButton")}
            </button>
          </div>
        </form>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Main Column */}
        <div className="min-w-0 space-y-6 lg:col-span-2">
          <section className="rounded-3xl border border-hairline bg-surface p-6 sm:p-7">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-2 text-xs font-medium">
                  <span className="rounded-md border border-hairline bg-canvas px-2.5 py-0.5 text-ink">
                    {translateCategory(t, api.category)}
                  </span>
                  <span className="rounded-md border border-hairline bg-canvas px-2.5 py-0.5 text-stone">
                    {translatePlatform(t, api.platform)} · {translateEnvironment(t, api.environment)}
                  </span>
                  <span
                    className={`rounded-md px-2.5 py-0.5 font-semibold ${api.is_official
                      ? "bg-cobalt-soft text-cobalt"
                      : "border border-hairline bg-canvas text-stone"
                      }`}
                  >
                    {api.is_official
                      ? t("catalog.officialBadge")
                      : t("catalog.thirdPartyBadge")}
                  </span>
                  {api.tags.includes("self-check") && (
                    <span className="rounded-md bg-emeraldProof-soft px-2.5 py-0.5 font-semibold text-emeraldProof">
                      {t("catalog.selfCheckBadge")}
                    </span>
                  )}
                  {!api.is_verified_source && (
                    <span className="rounded-md bg-saffron-soft px-2.5 py-0.5 font-semibold text-saffron">
                      {t("catalog.unverifiedNotice")}
                    </span>
                  )}
                </div>
                <h1 className="text-2xl font-bold text-ink sm:text-3xl">
                  {api.name}
                </h1>
              </div>

              <RatingBadge
                avgRating={api.avg_rating}
                ratingCount={api.rating_count}
              />
            </div>

            <p className="mt-4 whitespace-pre-line text-sm leading-relaxed text-stone sm:text-base">
              {api.description}
            </p>

            {api.tags.length > 0 && (
              <div className="mt-4 flex flex-wrap gap-2">
                {api.tags.map((tag) => (
                  <span
                    key={tag}
                    dir="ltr"
                    className="rounded-full border border-hairline bg-canvas px-3 py-1 font-mono text-xs text-stone"
                  >
                    #{tag}
                  </span>
                ))}
              </div>
            )}

            {api.source_reference && (
              <div className="mt-5 rounded-xl border border-hairline bg-canvas p-3.5 text-xs text-stone">
                <strong className="text-ink">{t("detail.sourceReference")}: </strong>
                <span>{api.source_reference}</span>
              </div>
            )}
          </section>

          {/* Copyable Code Snippets + Auth Passport */}
          <SnippetBox api={api} />

          {/* REST Doctor (Static OpenAPI Analysis) */}
          <RestDoctorCard
            slug={api.slug}
            report={api.rest_doctor_report}
            canRun={canManage}
            onUpdated={(report) =>
              setApi((prev) =>
                prev ? { ...prev, rest_doctor_report: report } : prev
              )
            }
          />

          {/* Ask About This API */}
          <section
            aria-labelledby="ask-api-heading"
            className="rounded-2xl border border-hairline bg-surface p-5 sm:p-6 space-y-4"
          >
            <div className="flex items-start gap-2.5">
              <MessageSquareText
                className="mt-0.5 h-5 w-5 shrink-0 text-cobalt"
                aria-hidden="true"
              />
              <div>
                <h2 id="ask-api-heading" className="text-xl font-bold text-ink">
                  {t("ai.askTitle")}
                </h2>
                <p className="mt-1 text-sm text-stone">{t("ai.askSubtitle")}</p>
              </div>
            </div>

            <div className="flex flex-wrap gap-2">
              {[t("ai.askPresetAuth"), t("ai.askPresetProof")].map((preset) => (
                <button
                  key={preset}
                  type="button"
                  onClick={() => {
                    setAskQuestion(preset);
                    void handleAskSubmit(preset);
                  }}
                  className="rounded-full border border-cobalt/30 bg-cobalt-soft px-3 py-1 text-xs font-semibold text-cobalt hover:bg-cobalt hover:text-white"
                >
                  {preset}
                </button>
              ))}
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                void handleAskSubmit(askQuestion);
              }}
              className="flex flex-col gap-2 sm:flex-row"
            >
              <label htmlFor="ask-api-input" className="sr-only">
                {t("ai.askTitle")}
              </label>
              <input
                id="ask-api-input"
                type="text"
                required
                minLength={3}
                value={askQuestion}
                onChange={(e) => setAskQuestion(e.target.value)}
                placeholder={t("ai.askPlaceholder")}
                className="flex-1 min-h-[42px] rounded-xl border border-hairline bg-canvas px-3.5 text-sm text-ink"
              />
              <button
                type="submit"
                disabled={askLoading}
                className="min-h-[42px] rounded-xl bg-cobalt px-5 py-2 text-xs font-semibold text-white hover:bg-cobalt-hover disabled:opacity-50"
              >
                {askLoading ? t("ai.building") : t("ai.askSubmit")}
              </button>
            </form>

            {askError && <ErrorBanner message={askError} />}

            {askResult && (
              <div className="rounded-xl border border-hairline bg-canvas p-4 space-y-2 text-sm">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span className="font-semibold text-stone">
                    {askResult.question}
                  </span>
                  <span className="rounded-full border border-hairline bg-surface px-2.5 py-0.5 font-mono text-[11px] text-cobalt">
                    {askResult.generation_mode === "gemini"
                      ? t("ai.modeGemini")
                      : t("ai.modeFallback")}
                  </span>
                </div>
                <p className="text-ink leading-relaxed">{askResult.answer}</p>
                {askResult.warnings.length > 0 && (
                  <ul className="list-disc space-y-1 ps-4 text-xs text-saffron">
                    {askResult.warnings.map((w, idx) => (
                      <li key={idx}>{w}</li>
                    ))}
                  </ul>
                )}
              </div>
            )}
          </section>

          {/* Secret-Redacting Debugging Assistant bound to this API */}
          <DebugAssistantCard apiSlug={api.slug} />

          {/* Proof Verification History */}
          <section
            aria-labelledby="proof-history-heading"
            className="rounded-2xl border border-hairline bg-surface p-5 sm:p-6"
          >
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 id="proof-history-heading" className="text-xl font-bold text-ink">
                  {t("proof.panelTitle")}
                </h2>
                <p className="mt-1 text-sm text-stone">
                  {t("proof.panelSubtitle")}
                </p>
              </div>
              {canManage && (
                <button
                  type="button"
                  disabled={checkingLive}
                  onClick={handleRunProofCheck}
                  className="inline-flex min-h-[40px] items-center gap-2 rounded-xl bg-cobalt px-4 py-2 text-xs font-semibold text-white hover:bg-cobalt-hover disabled:opacity-50"
                >
                  <RefreshCw
                    className={`h-3.5 w-3.5 ${checkingLive ? "animate-spin" : ""}`}
                    aria-hidden="true"
                  />
                  <span>
                    {checkingLive
                      ? t("proof.runningCheck")
                      : t("proof.runCheckButton")}
                  </span>
                </button>
              )}
            </div>

            {checkError && (
              <div className="mt-4">
                <ErrorBanner message={checkError} />
              </div>
            )}

            <div className="mt-4 rounded-xl border border-hairline bg-canvas p-4">
              <ProofBadge
                resultKind={api.latest_result_kind}
                uptimePct={api.uptime_pct}
                avgLatencyMs={api.avg_latency_ms}
                checkCount={checkCount}
              />
              <p className="mt-2 font-mono text-xs text-stone">
                {windowLabel
                  ? `${windowLabel} (${formatUtcTimestamp(timeWindow!.first_checked_at)} → ${formatUtcTimestamp(timeWindow!.last_checked_at)})`
                  : t("proof.noWindowYet")}
              </p>
            </div>

            {checks.length === 0 ? (
              <p className="mt-4 text-sm text-stone">{t("proof.historyEmpty")}</p>
            ) : (
              <div className="mt-4 overflow-x-auto">
                <table className="w-full border-collapse text-start text-xs">
                  <thead>
                    <tr className="border-b border-hairline text-stone">
                      <th className="py-2 pe-3 font-semibold">{t("proof.columnWhen")}</th>
                      <th className="py-2 pe-3 font-semibold">{t("proof.columnOutcome")}</th>
                      <th className="py-2 pe-3 font-semibold">{t("proof.columnHttp")}</th>
                      <th className="py-2 pe-3 font-semibold">{t("proof.columnLatency")}</th>
                      <th className="py-2 font-semibold">{t("proof.columnWhatTested")}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-hairline">
                    {checks.map((chk) => (
                      <tr key={chk.id} className="align-top">
                        <td className="whitespace-nowrap py-2.5 pe-3 font-mono text-stone">
                          {formatUtcTimestamp(chk.checked_at)}
                        </td>
                        <td className="whitespace-nowrap py-2.5 pe-3 font-semibold text-ink">
                          {translateProofResultKind(t, chk.result_kind)}
                        </td>
                        <td className="whitespace-nowrap py-2.5 pe-3 font-mono text-stone tabular-nums">
                          {chk.status_code ?? "—"}
                        </td>
                        <td className="whitespace-nowrap py-2.5 pe-3 font-mono text-stone tabular-nums">
                          {chk.latency_ms !== null ? `${chk.latency_ms} ms` : "—"}
                        </td>
                        <td className="py-2.5 text-ink">
                          <p>{localizeProofTested(t, lang, chk)}</p>
                          {chk.error_message && (
                            <p className="mt-1 font-mono text-[11px] text-terracotta">
                              {chk.error_message}
                            </p>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {checksTotalPages > 1 && (
                  <div className="mt-4 flex items-center justify-between border-t border-hairline pt-3 text-xs">
                    <button
                      type="button"
                      disabled={checksPage <= 1}
                      onClick={() => setChecksPage((p) => Math.max(1, p - 1))}
                      className="min-h-[34px] rounded-lg border border-hairline bg-canvas px-3 py-1 font-semibold text-ink disabled:opacity-40"
                    >
                      {t("catalog.previousPage")}
                    </button>
                    <span className="font-mono text-stone tabular-nums">
                      {t("catalog.pageSummary", {
                        page: checksPage,
                        totalPages: checksTotalPages,
                      })}
                    </span>
                    <button
                      type="button"
                      disabled={checksPage >= checksTotalPages}
                      onClick={() =>
                        setChecksPage((p) => Math.min(checksTotalPages, p + 1))
                      }
                      className="min-h-[34px] rounded-lg border border-hairline bg-canvas px-3 py-1 font-semibold text-ink disabled:opacity-40"
                    >
                      {t("catalog.nextPage")}
                    </button>
                  </div>
                )}
              </div>
            )}
          </section>

          {/* Community Ratings & Review Form */}
          <section
            aria-labelledby="ratings-heading"
            className="rounded-2xl border border-hairline bg-surface p-5 sm:p-6"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 id="ratings-heading" className="text-xl font-bold text-ink">
                {t("detail.ratingsTitle")}
              </h2>
              <RatingBadge
                avgRating={api.avg_rating}
                ratingCount={api.rating_count}
              />
            </div>

            {canRate ? (
              <form
                onSubmit={handleRateSubmit}
                className="mt-4 space-y-3 rounded-xl border border-hairline bg-canvas p-4"
              >
                <h3 className="text-sm font-bold text-ink">
                  {myRating ? t("detail.updateRatingHeading") : t("detail.rateHeading")}
                </h3>
                {ratingError && <ErrorBanner message={ratingError} />}
                {ratingSuccess && <SuccessBanner message={ratingSuccess} />}

                <div className="flex flex-wrap items-center gap-3">
                  <label
                    htmlFor="rating-score"
                    className="text-xs font-semibold text-ink"
                  >
                    {t("detail.rateScoreLabel")}
                  </label>
                  <select
                    id="rating-score"
                    value={ratingScore}
                    onChange={(e) => setRatingScore(Number(e.target.value))}
                    className="min-h-[38px] rounded-lg border border-hairline bg-surface px-3 py-1 text-sm font-semibold text-ink"
                  >
                    {[5, 4, 3, 2, 1].map((s) => (
                      <option key={s} value={s}>
                        {s} / 5
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label
                    htmlFor="rating-comment"
                    className="block text-xs font-semibold text-ink"
                  >
                    {t("detail.rateCommentLabel")}
                  </label>
                  <textarea
                    id="rating-comment"
                    rows={2}
                    maxLength={1000}
                    value={ratingComment}
                    onChange={(e) => setRatingComment(e.target.value)}
                    placeholder={t("detail.rateCommentPlaceholder")}
                    className="mt-1 w-full rounded-lg border border-hairline bg-surface px-3 py-2 text-sm text-ink"
                  />
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="submit"
                    disabled={ratingSubmitting}
                    className="inline-flex min-h-[40px] items-center gap-1.5 rounded-xl bg-cobalt px-4 py-2 text-xs font-semibold text-white hover:bg-cobalt-hover disabled:opacity-50"
                  >
                    <Star className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>
                      {ratingSubmitting
                        ? t("detail.rateSubmitting")
                        : myRating
                          ? t("detail.updateRatingButton")
                          : t("detail.rateSubmit")}
                    </span>
                  </button>

                  {myRating && (
                    confirmDeleteRating ? (
                      <>
                        <button
                          type="button"
                          disabled={ratingSubmitting}
                          onClick={handleDeleteMyRating}
                          className="min-h-[40px] rounded-xl bg-terracotta px-4 py-2 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-50"
                        >
                          {t("detail.confirmDeleteRatingButton")}
                        </button>
                        <button
                          type="button"
                          disabled={ratingSubmitting}
                          onClick={() => setConfirmDeleteRating(false)}
                          className="min-h-[40px] rounded-xl border border-hairline bg-surface px-3 py-2 text-xs font-semibold text-stone"
                        >
                          {t("submissions.cancelButton")}
                        </button>
                      </>
                    ) : (
                      <button
                        type="button"
                        disabled={ratingSubmitting}
                        onClick={() => setConfirmDeleteRating(true)}
                        className="min-h-[40px] rounded-xl border border-terracotta/40 bg-terracotta-soft px-4 py-2 text-xs font-semibold text-terracotta hover:bg-terracotta hover:text-white"
                      >
                        {t("detail.deleteRatingButton")}
                      </button>
                    )
                  )}
                </div>
              </form>
            ) : (
              <p className="mt-3 rounded-xl border border-hairline bg-canvas px-4 py-3 text-xs text-stone">
                {user?.id === api.owner_id ? (
                  t("detail.rateOwnerHint")
                ) : (
                  <>
                    {t("detail.rateVisitorHint")}{" "}
                    {!user && (
                      <Link
                        to="/auth"
                        className="font-semibold text-cobalt hover:underline"
                      >
                        {t("nav.signIn")}
                      </Link>
                    )}
                  </>
                )}
              </p>
            )}

            {ratings.length === 0 ? (
              <p className="mt-4 text-sm text-stone">{t("detail.ratingsEmpty")}</p>
            ) : (
              <>
                <ul className="mt-4 space-y-3">
                  {ratings.map((r) => (
                    <li
                      key={r.id}
                      className="rounded-xl border border-hairline bg-canvas p-4"
                    >
                      <div className="flex items-center justify-between gap-2 text-xs">
                        <span className="inline-flex items-center gap-1 font-bold text-ink">
                          <Star
                            className="h-3.5 w-3.5 fill-saffron text-saffron"
                            aria-hidden="true"
                          />
                          {r.score} / 5
                        </span>
                        <span className="font-mono text-stone">
                          {formatUtcTimestamp(r.created_at)}
                        </span>
                      </div>
                      {r.comment && (
                        <p className="mt-2 text-sm text-ink">{r.comment}</p>
                      )}
                    </li>
                  ))}
                </ul>
                {ratingsTotalPages > 1 && (
                  <div className="mt-4 flex items-center justify-between border-t border-hairline pt-3 text-xs">
                    <button
                      type="button"
                      disabled={ratingsPage <= 1}
                      onClick={() => setRatingsPage((p) => Math.max(1, p - 1))}
                      className="min-h-[34px] rounded-lg border border-hairline bg-canvas px-3 py-1 font-semibold text-ink disabled:opacity-40"
                    >
                      {t("catalog.previousPage")}
                    </button>
                    <span className="font-mono text-stone tabular-nums">
                      {t("catalog.pageSummary", {
                        page: ratingsPage,
                        totalPages: ratingsTotalPages,
                      })}
                    </span>
                    <button
                      type="button"
                      disabled={ratingsPage >= ratingsTotalPages}
                      onClick={() =>
                        setRatingsPage((p) => Math.min(ratingsTotalPages, p + 1))
                      }
                      className="min-h-[34px] rounded-lg border border-hairline bg-canvas px-3 py-1 font-semibold text-ink disabled:opacity-40"
                    >
                      {t("catalog.nextPage")}
                    </button>
                  </div>
                )}
              </>
            )}
          </section>
        </div>

        {/* Right Telemetry & Endpoint Rail */}
        <aside className="min-w-0 space-y-5">
          <div className="rounded-2xl border border-hairline bg-surface p-5 space-y-4">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-cobalt">
              <Activity className="h-4 w-4" aria-hidden="true" />
              <span>{t("detail.endpointMetadata")}</span>
            </div>

            <dl className="space-y-3 text-xs">
              <div>
                <dt className="font-semibold text-stone">
                  {t("detail.definitionUrl")}
                </dt>
                <dd dir="ltr" className="mt-0.5 break-all text-start font-mono text-ink">
                  {safeDefinitionUrl ? (
                    <a
                      href={safeDefinitionUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-cobalt hover:underline"
                    >
                      <span>{safeDefinitionUrl}</span>
                      <ExternalLink className="h-3 w-3 shrink-0" aria-hidden="true" />
                    </a>
                  ) : (
                    api.definition_url
                  )}
                </dd>
              </div>

              <div>
                <dt className="font-semibold text-stone">{t("detail.baseUrl")}</dt>
                <dd dir="ltr" className="mt-0.5 break-all text-start font-mono text-ink">
                  {safeBaseUrl ?? api.base_url}
                </dd>
              </div>

              <div className="grid grid-cols-2 gap-3 pt-1">
                <div>
                  <dt className="font-semibold text-stone">{t("detail.format")}</dt>
                  <dd className="mt-0.5 text-ink">
                    {translateFormat(t, api.definition_format)}
                  </dd>
                </div>
                <div>
                  <dt className="font-semibold text-stone">
                    {t("detail.authMethod")}
                  </dt>
                  <dd className="mt-0.5 text-ink">
                    {translateAuthMethod(t, api.auth_method)}
                  </dd>
                </div>
              </div>
            </dl>
          </div>

          {api.github_repo && (
            <div className="rounded-2xl border border-hairline bg-surface p-5 space-y-2.5">
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-ink">
                <GitBranch className="h-4 w-4 text-cobalt" aria-hidden="true" />
                <span>{t("proof.githubTitle")}</span>
              </div>
              <p className="font-mono text-xs font-semibold text-cobalt">
                {api.github_repo}
              </p>
              {ghActivity?.status === "ok" && (
                <div className="flex flex-wrap gap-3 font-mono text-xs text-stone">
                  <span>★ {ghActivity.stars ?? 0}</span>
                  <span>status: {ghActivity.activity_status}</span>
                  {ghActivity.license && <span>{ghActivity.license}</span>}
                </div>
              )}
              <p className="text-xs text-stone">
                {localizeGithubProves(t, lang, ghActivity)}
              </p>
            </div>
          )}

          <McpSetupCard apiSlug={api.slug} apiName={api.name} />
        </aside>
      </div>
    </div>
  );
}
