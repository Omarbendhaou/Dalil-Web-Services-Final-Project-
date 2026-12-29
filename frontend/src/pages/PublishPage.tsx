import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { ErrorBanner, SuccessBanner } from "../components/StateBlocks";
import { useAuth } from "../context/AuthContext";
import {
  translateAuthMethod,
  translateCategory,
  translateEnvironment,
  translateFormat,
  translatePlatform,
  useTranslation,
} from "../i18n";
import { ApiRequestError, dalilApi } from "../lib/apiClient";
import type {
  ApiEntry,
  ApiEnvironment,
  ApiPlatform,
  AuthMethod,
  DefinitionFormat,
  FilterMetadata,
} from "../types/api";

const FALLBACK_CATEGORIES = [
  "Payments & FinTech",
  "Government & Open Data",
  "Transport & Maps",
  "Logistics & Delivery",
  "Telecom & SMS",
  "Identity & KYC",
  "Weather & Environment",
  "Commerce & Invoices",
  "Other",
];

export function PublishPage() {
  const { user } = useAuth();
  const { t } = useTranslation();
  const [meta, setMeta] = useState<FilterMetadata | null>(null);

  const [name, setName] = useState("");
  const [definitionUrl, setDefinitionUrl] = useState("");
  const [definitionFormat, setDefinitionFormat] =
    useState<DefinitionFormat>("openapi");
  const [isOfficial, setIsOfficial] = useState(true);
  const [logoUrl, setLogoUrl] = useState("");
  const [category, setCategory] = useState(FALLBACK_CATEGORIES[0]);
  const [tagsRaw, setTagsRaw] = useState("");
  const [description, setDescription] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [platform, setPlatform] = useState<ApiPlatform>("all");
  const [environment, setEnvironment] = useState<ApiEnvironment>("production");
  const [authMethod, setAuthMethod] = useState<AuthMethod>("none");
  const [githubRepo, setGithubRepo] = useState("");

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [createdApi, setCreatedApi] = useState<ApiEntry | null>(null);

  useEffect(() => {
    dalilApi
      .getFilterMeta()
      .then((data) => {
        setMeta(data);
        if (data.categories.length > 0) {
          setCategory(data.categories[0]);
        }
      })
      .catch(() => {});
  }, []);

  if (!user) {
    return (
      <div className="mx-auto max-w-xl rounded-3xl border border-hairline bg-surface p-8 text-center">
        <h1 className="text-2xl font-bold text-ink">
          {t("publish.signInRequiredTitle")}
        </h1>
        <p className="mt-2 text-sm text-stone">
          {t("publish.signInRequiredBody")}
        </p>
        <Link
          to="/auth"
          state={{ from: "/publish" }}
          className="mt-5 inline-flex min-h-[42px] items-center rounded-xl bg-cobalt px-5 py-2.5 text-sm font-semibold text-white hover:bg-cobalt-hover"
        >
          {t("publish.goToSignIn")}
        </Link>
      </div>
    );
  }

  const trimmedLength = description.trim().length;
  const remainingChars = Math.max(0, 150 - trimmedLength);

  const isHttpsUrl = (raw: string): boolean => {
    try {
      const parsed = new URL(raw);
      return parsed.protocol === "https:" && Boolean(parsed.hostname);
    } catch {
      return false;
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setCreatedApi(null);

    if (
      !isHttpsUrl(definitionUrl.trim()) ||
      (baseUrl.trim() && !isHttpsUrl(baseUrl.trim())) ||
      (logoUrl.trim() && !isHttpsUrl(logoUrl.trim()))
    ) {
      setError(t("publish.httpsRequiredError"));
      return;
    }

    if (trimmedLength < 150) {
      setError(t("publish.shortDescriptionError"));
      return;
    }

    setSubmitting(true);
    try {
      const tags = tagsRaw
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean);

      const created = await dalilApi.publishApi({
        name: name.trim(),
        definition_url: definitionUrl.trim(),
        definition_format: definitionFormat,
        is_official: isOfficial,
        logo_url: logoUrl.trim() || null,
        category,
        tags,
        description: description.trim(),
        base_url: baseUrl.trim() || null,
        platform,
        environment,
        auth_method: authMethod,
        github_repo: githubRepo.trim() || null,
      });
      setCreatedApi(created);
      setName("");
      setDefinitionUrl("");
      setLogoUrl("");
      setTagsRaw("");
      setDescription("");
      setBaseUrl("");
      setGithubRepo("");
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="rounded-3xl border border-hairline bg-surface p-6 sm:p-8">
        <h1 className="text-2xl font-bold text-ink sm:text-3xl">
          {t("publish.title")}
        </h1>
        <p className="mt-2 text-sm text-stone">{t("publish.subtitle")}</p>

        {error && (
          <div className="mt-5">
            <ErrorBanner message={error} />
          </div>
        )}

        {createdApi && (
          <div className="mt-5 space-y-3">
            <SuccessBanner
              message={`${t("publish.successTitle")}: ${t("publish.successBody", {
                name: createdApi.name,
                status: createdApi.status,
              })}`}
            />
            <Link
              to={`/apis/${createdApi.slug}`}
              className="inline-flex text-xs font-semibold text-cobalt hover:underline"
            >
              {t("publish.viewSubmission")} →
            </Link>
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-5">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="pub-name"
                className="block text-xs font-semibold text-ink"
              >
                {t("publish.nameLabel")}
              </label>
              <input
                id="pub-name"
                required
                minLength={2}
                maxLength={150}
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="mt-1 w-full min-h-[42px] rounded-xl border border-hairline bg-canvas px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label
                htmlFor="pub-category"
                className="block text-xs font-semibold text-ink"
              >
                {t("publish.categoryLabel")}
              </label>
              <select
                id="pub-category"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="mt-1 w-full min-h-[42px] rounded-xl border border-hairline bg-canvas px-3 py-2 text-sm"
              >
                {(meta?.categories ?? FALLBACK_CATEGORIES).map((cat) => (
                  <option key={cat} value={cat}>
                    {translateCategory(t, cat)}
                  </option>
                ))}
              </select>
            </div>

            <div className="sm:col-span-2">
              <label
                htmlFor="pub-def-url"
                className="block text-xs font-semibold text-ink"
              >
                {t("publish.definitionUrlLabel")}
              </label>
              <input
                id="pub-def-url"
                type="url"
                required
                placeholder="https://api.example.tn/openapi.json"
                value={definitionUrl}
                onChange={(e) => setDefinitionUrl(e.target.value)}
                className="mt-1 w-full min-h-[42px] rounded-xl border border-hairline bg-canvas px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label
                htmlFor="pub-format"
                className="block text-xs font-semibold text-ink"
              >
                {t("publish.definitionFormatLabel")}
              </label>
              <select
                id="pub-format"
                value={definitionFormat}
                onChange={(e) =>
                  setDefinitionFormat(e.target.value as DefinitionFormat)
                }
                className="mt-1 w-full min-h-[42px] rounded-xl border border-hairline bg-canvas px-3 py-2 text-sm"
              >
                {(
                  meta?.definition_formats ?? [
                    "openapi",
                    "blueprint",
                    "raml",
                    "wadl",
                    "discovery",
                    "other",
                  ]
                ).map((fmt) => (
                  <option key={fmt} value={fmt}>
                    {translateFormat(t, fmt)}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="pub-auth-method"
                className="block text-xs font-semibold text-ink"
              >
                {t("publish.authMethodLabel")}
              </label>
              <select
                id="pub-auth-method"
                value={authMethod}
                onChange={(e) => setAuthMethod(e.target.value as AuthMethod)}
                className="mt-1 w-full min-h-[42px] rounded-xl border border-hairline bg-canvas px-3 py-2 text-sm"
              >
                {(
                  meta?.auth_methods ?? [
                    "none",
                    "api_key",
                    "basic",
                    "hmac",
                    "oauth2",
                  ]
                ).map((m) => (
                  <option key={m} value={m}>
                    {translateAuthMethod(t, m)}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="pub-platform"
                className="block text-xs font-semibold text-ink"
              >
                {t("publish.platformLabel")}
              </label>
              <select
                id="pub-platform"
                value={platform}
                onChange={(e) => setPlatform(e.target.value as ApiPlatform)}
                className="mt-1 w-full min-h-[42px] rounded-xl border border-hairline bg-canvas px-3 py-2 text-sm"
              >
                {(
                  meta?.platforms ?? [
                    "web",
                    "mobile",
                    "cloud",
                    "iot",
                    "government",
                    "all",
                  ]
                ).map((p) => (
                  <option key={p} value={p}>
                    {translatePlatform(t, p)}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="pub-env"
                className="block text-xs font-semibold text-ink"
              >
                {t("publish.environmentLabel")}
              </label>
              <select
                id="pub-env"
                value={environment}
                onChange={(e) =>
                  setEnvironment(e.target.value as ApiEnvironment)
                }
                className="mt-1 w-full min-h-[42px] rounded-xl border border-hairline bg-canvas px-3 py-2 text-sm"
              >
                {(meta?.environments ?? ["production", "sandbox", "both"]).map(
                  (env) => (
                    <option key={env} value={env}>
                      {translateEnvironment(t, env)}
                    </option>
                  )
                )}
              </select>
            </div>

            <div>
              <label
                htmlFor="pub-base-url"
                className="block text-xs font-semibold text-ink"
              >
                {t("publish.baseUrlLabel")}
              </label>
              <input
                id="pub-base-url"
                type="url"
                placeholder="https://api.example.tn"
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
                className="mt-1 w-full min-h-[42px] rounded-xl border border-hairline bg-canvas px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label
                htmlFor="pub-logo-url"
                className="block text-xs font-semibold text-ink"
              >
                {t("publish.logoUrlLabel")}
              </label>
              <input
                id="pub-logo-url"
                type="url"
                placeholder="https://api.example.tn/logo.png"
                value={logoUrl}
                onChange={(e) => setLogoUrl(e.target.value)}
                className="mt-1 w-full min-h-[42px] rounded-xl border border-hairline bg-canvas px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label
                htmlFor="pub-tags"
                className="block text-xs font-semibold text-ink"
              >
                {t("publish.tagsLabel")}
              </label>
              <input
                id="pub-tags"
                placeholder={t("publish.tagsPlaceholder")}
                value={tagsRaw}
                onChange={(e) => setTagsRaw(e.target.value)}
                className="mt-1 w-full min-h-[42px] rounded-xl border border-hairline bg-canvas px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label
                htmlFor="pub-github"
                className="block text-xs font-semibold text-ink"
              >
                {t("publish.githubRepoLabel")}
              </label>
              <input
                id="pub-github"
                placeholder="owner/repo"
                value={githubRepo}
                onChange={(e) => setGithubRepo(e.target.value)}
                className="mt-1 w-full min-h-[42px] rounded-xl border border-hairline bg-canvas px-3 py-2 text-sm"
              />
            </div>
          </div>

          <label className="flex items-center gap-2.5 text-sm font-medium text-ink">
            <input
              type="checkbox"
              checked={isOfficial}
              onChange={(e) => setIsOfficial(e.target.checked)}
              className="h-4 w-4 rounded border-hairline text-cobalt"
            />
            <span>{t("publish.isOfficialLabel")}</span>
          </label>

          <div>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <label
                htmlFor="pub-description"
                className="block text-xs font-semibold text-ink"
              >
                {t("publish.descriptionLabel")}
              </label>
              <span
                className={`font-mono text-xs tabular-nums ${
                  remainingChars === 0 ? "text-emeraldProof" : "text-saffron"
                }`}
              >
                {remainingChars === 0
                  ? t("publish.charCountOk", { count: trimmedLength })
                  : t("publish.charCountRemaining", {
                      count: trimmedLength,
                      remaining: remainingChars,
                    })}
              </span>
            </div>
            <textarea
              id="pub-description"
              rows={5}
              required
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="mt-1 w-full rounded-xl border border-hairline bg-canvas px-3 py-2 text-sm"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="min-h-[44px] rounded-xl bg-cobalt px-6 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-cobalt-hover disabled:opacity-50"
          >
            {submitting ? t("publish.submitting") : t("publish.submitButton")}
          </button>
        </form>
      </div>
    </div>
  );
}
