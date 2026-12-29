import { Database, LayoutGrid, List, Search, SlidersHorizontal, Sparkles, X } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { ApiCard } from "../components/ApiCard";
import type { AiPanelTab } from "../components/AiSidePanel";
import {
  CatalogSkeleton,
  EmptyCatalogState,
  ErrorBanner,
} from "../components/StateBlocks";
import { useAuth } from "../context/AuthContext";
import {
  translateCategory,
  translateEnvironment,
  translateFormat,
  translatePlatform,
  translateAuthMethod,
  useTranslation,
} from "../i18n";
import { ApiRequestError, dalilApi } from "../lib/apiClient";
import type {
  ApiEntry,
  AuthMethod,
  DefinitionFormat,
  FilterMetadata,
  SortOption,
} from "../types/api";

export function CatalogPage({
  onOpenAiPanel,
}: {
  onOpenAiPanel?: (tab?: AiPanelTab) => void;
}) {
  const { user } = useAuth();
  const { t } = useTranslation();
  const [searchParams, setSearchParams] = useSearchParams();
  const [meta, setMeta] = useState<FilterMetadata | null>(null);
  const [apis, setApis] = useState<ApiEntry[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);

  const q = searchParams.get("q") ?? "";
  const category = searchParams.get("category") ?? "";
  const platform = searchParams.get("platform") ?? "";
  const tag = searchParams.get("tag") ?? "";
  const environment = searchParams.get("environment") ?? "";
  const definitionFormat = (searchParams.get("format") ?? "") as DefinitionFormat | "";
  const authMethod = (searchParams.get("auth") ?? "") as AuthMethod | "";
  const originFilter = searchParams.get("origin") ?? "";
  const verifiedOnly = searchParams.get("verified") === "true";
  const rawSort = searchParams.get("sort");
  const sort: SortOption =
    rawSort === "name" ||
    rawSort === "rating" ||
    rawSort === "reliability" ||
    rawSort === "rest_doctor"
      ? rawSort
      : "newest";
  const rawPage = Number(searchParams.get("page") ?? "1");
  const page = Number.isFinite(rawPage) && rawPage >= 1 ? Math.floor(rawPage) : 1;
  const layout: "grid" | "list" = searchParams.get("view") === "list" ? "list" : "grid";

  const [searchInput, setSearchInput] = useState(q);

  useEffect(() => {
    setSearchInput(q);
  }, [q]);

  const updateQueryParams = useCallback(
    (patch: Record<string, string | number | null | undefined>) => {
      setSearchParams((prev) => {
        const next = new URLSearchParams(prev);
        for (const [key, val] of Object.entries(patch)) {
          if (
            val === undefined ||
            val === null ||
            val === "" ||
            (key === "page" && Number(val) <= 1) ||
            (key === "sort" && val === "newest") ||
            (key === "view" && val === "grid")
          ) {
            next.delete(key);
          } else {
            next.set(key, String(val));
          }
        }
        return next;
      });
    },
    [setSearchParams]
  );

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [requestingMissing, setRequestingMissing] = useState(false);
  const [requestedMissing, setRequestedMissing] = useState(false);

  useEffect(() => {
    let active = true;
    dalilApi
      .getFilterMeta()
      .then((data) => {
        if (active) setMeta(data);
      })
      .catch(() => {
        // Catalog still works even if dropdown metadata fails independently
      });
    return () => {
      active = false;
    };
  }, []);

  const fetchCatalog = useCallback(async () => {
    setLoading(true);
    setError(null);
    setRequestedMissing(false);
    try {
      const res = await dalilApi.listApis({
        q,
        category: category || undefined,
        platform: platform || undefined,
        tag: tag || undefined,
        environment: environment || undefined,
        definitionFormat: definitionFormat || undefined,
        authMethod: authMethod || undefined,
        isOfficial:
          originFilter === "official"
            ? true
            : originFilter === "third_party"
              ? false
              : undefined,
        verifiedOnly: verifiedOnly || undefined,
        sort,
        page,
        pageSize: 12,
      });
      setApis(res.items);
      setTotal(res.total);
      setTotalPages(res.total_pages);
    } catch (err) {
      const msg =
        err instanceof ApiRequestError ? err.message : t("errors.unexpected");
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [
    q,
    category,
    platform,
    tag,
    environment,
    definitionFormat,
    authMethod,
    originFilter,
    verifiedOnly,
    sort,
    page,
    t,
  ]);

  const handleRequestMissingApi = async () => {
    const trimmed = q.trim();
    if (trimmed.length < 3 || requestingMissing || requestedMissing) return;
    setRequestingMissing(true);
    try {
      await dalilApi.createSearchRequest(trimmed);
      setRequestedMissing(true);
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setRequestingMissing(false);
    }
  };

  useEffect(() => {
    void fetchCatalog();
  }, [fetchCatalog]);

  const handleSearchSubmit = (e: FormEvent) => {
    e.preventDefault();
    updateQueryParams({ q: searchInput.trim(), page: 1 });
  };

  const resetFilters = () => {
    setSearchInput("");
    setSearchParams((prev) => {
      const next = new URLSearchParams();
      if (prev.get("view") === "list") {
        next.set("view", "list");
      }
      return next;
    });
  };

  const hasActiveFilters = Boolean(
    q ||
      category ||
      platform ||
      tag ||
      environment ||
      definitionFormat ||
      authMethod ||
      originFilter ||
      verifiedOnly
  );

  return (
    <div className="space-y-8">
      {/* Compact Hero featuring Dalil's Core Promise */}
      <section className="rounded-3xl border border-hairline bg-surface p-6 shadow-sm sm:p-8 lg:p-10">
        <div className="max-w-3xl space-y-3">
          <p className="inline-flex items-center gap-2 rounded-full border border-cobalt/20 bg-cobalt-soft px-3 py-1 text-xs font-semibold text-cobalt">
            <span>{t("brand.name")}</span>
            <span aria-hidden="true">·</span>
            <span>{t("brand.arabic")}</span>
            <span aria-hidden="true">·</span>
            <span>{t("brand.tagline")}</span>
          </p>
          <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl lg:text-4xl">
            {t("brand.promise")}
          </h1>
          <p className="text-sm text-stone sm:text-base">{t("catalog.heading")}</p>
        </div>

        <form
          onSubmit={handleSearchSubmit}
          role="search"
          aria-label={t("catalog.searchLabel")}
          className="mt-6 flex flex-col gap-3 sm:flex-row"
        >
          <label htmlFor="catalog-search-input" className="sr-only">
            {t("catalog.searchLabel")}
          </label>
          <div className="relative flex-1">
            <Search
              className="pointer-events-none absolute start-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-stone"
              aria-hidden="true"
            />
            <input
              id="catalog-search-input"
              type="search"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder={t("catalog.searchPlaceholder")}
              className="w-full min-h-[46px] rounded-xl border border-hairline bg-canvas pe-4 ps-10 text-sm text-ink placeholder:text-stone/70"
            />
          </div>
          <button
            type="submit"
            className="min-h-[46px] rounded-xl bg-cobalt px-6 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-cobalt-hover"
          >
            {t("catalog.searchSubmit")}
          </button>
          {onOpenAiPanel && (
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => onOpenAiPanel("goal")}
                className="inline-flex min-h-[46px] items-center gap-1.5 rounded-xl border border-cobalt/30 bg-cobalt-soft px-4 py-2 text-xs font-semibold text-cobalt hover:bg-cobalt hover:text-white"
              >
                <Sparkles className="h-4 w-4" aria-hidden="true" />
                <span>{t("ai.tabGoal")}</span>
              </button>
              <button
                type="button"
                onClick={() => onOpenAiPanel("ckan")}
                className="inline-flex min-h-[46px] items-center gap-1.5 rounded-xl border border-hairline bg-canvas px-4 py-2 text-xs font-semibold text-ink hover:bg-hairline/40"
              >
                <Database className="h-4 w-4 text-cobalt" aria-hidden="true" />
                <span>{t("ai.tabOpenData")}</span>
              </button>
            </div>
          )}
        </form>
      </section>

      {/* Dropdown Filters, Sort, and Grid/List Toggle */}
      <section
        aria-label="Catalog filters and layout controls"
        className="rounded-2xl border border-hairline bg-surface p-4 sm:p-5"
      >
        <div className="flex flex-wrap items-end gap-3">
          <div className="flex items-center gap-2 self-center pe-2 text-xs font-bold uppercase tracking-wider text-stone">
            <SlidersHorizontal className="h-4 w-4 text-cobalt" aria-hidden="true" />
            <span>{t("catalog.filtersTitle")}</span>
          </div>

          <div className="min-w-[170px] flex-1">
            <label
              htmlFor="filter-category"
              className="block text-xs font-semibold text-stone"
            >
              {t("catalog.categoryLabel")}
            </label>
            <select
              id="filter-category"
              value={category}
              onChange={(e) => {
                updateQueryParams({ category: e.target.value, page: 1 });
              }}
              className="mt-1 w-full min-h-[40px] rounded-lg border border-hairline bg-canvas px-3 py-1.5 text-sm text-ink"
            >
              <option value="">{t("catalog.allCategories")}</option>
              {(meta?.categories ?? []).map((cat) => (
                <option key={cat} value={cat}>
                  {translateCategory(t, cat)}
                </option>
              ))}
            </select>
          </div>

          <div className="min-w-[140px] flex-1">
            <label
              htmlFor="filter-platform"
              className="block text-xs font-semibold text-stone"
            >
              {t("catalog.platformLabel")}
            </label>
            <select
              id="filter-platform"
              value={platform}
              onChange={(e) => {
                updateQueryParams({ platform: e.target.value, page: 1 });
              }}
              className="mt-1 w-full min-h-[40px] rounded-lg border border-hairline bg-canvas px-3 py-1.5 text-sm text-ink"
            >
              <option value="">{t("catalog.allPlatforms")}</option>
              {(meta?.platforms ?? []).map((p) => (
                <option key={p} value={p}>
                  {translatePlatform(t, p)}
                </option>
              ))}
            </select>
          </div>

          <div className="min-w-[150px] flex-1">
            <label
              htmlFor="filter-tag"
              className="block text-xs font-semibold text-stone"
            >
              {t("catalog.tagLabel")}
            </label>
            <select
              id="filter-tag"
              value={tag}
              onChange={(e) => {
                updateQueryParams({ tag: e.target.value, page: 1 });
              }}
              className="mt-1 w-full min-h-[40px] rounded-lg border border-hairline bg-canvas px-3 py-1.5 text-sm text-ink"
            >
              <option value="">{t("catalog.allTags")}</option>
              {(meta?.tags ?? []).map((tg) => (
                <option key={tg} value={tg}>
                  #{tg}
                </option>
              ))}
            </select>
          </div>

          <div className="min-w-[150px] flex-1">
            <label
              htmlFor="filter-environment"
              className="block text-xs font-semibold text-stone"
            >
              {t("catalog.environmentLabel")}
            </label>
            <select
              id="filter-environment"
              value={environment}
              onChange={(e) => {
                updateQueryParams({ environment: e.target.value, page: 1 });
              }}
              className="mt-1 w-full min-h-[40px] rounded-lg border border-hairline bg-canvas px-3 py-1.5 text-sm text-ink"
            >
              <option value="">{t("catalog.allEnvironments")}</option>
              {(meta?.environments ?? []).map((env) => (
                <option key={env} value={env}>
                  {translateEnvironment(t, env)}
                </option>
              ))}
            </select>
          </div>

          <div className="min-w-[150px] flex-1">
            <label
              htmlFor="filter-format"
              className="block text-xs font-semibold text-stone"
            >
              {t("catalog.formatLabel")}
            </label>
            <select
              id="filter-format"
              value={definitionFormat}
              onChange={(e) => {
                updateQueryParams({ format: e.target.value, page: 1 });
              }}
              className="mt-1 w-full min-h-[40px] rounded-lg border border-hairline bg-canvas px-3 py-1.5 text-sm text-ink"
            >
              <option value="">{t("catalog.allFormats")}</option>
              {(meta?.definition_formats ?? []).map((fmt) => (
                <option key={fmt} value={fmt}>
                  {translateFormat(t, fmt)}
                </option>
              ))}
            </select>
          </div>

          <div className="min-w-[150px] flex-1">
            <label
              htmlFor="filter-auth"
              className="block text-xs font-semibold text-stone"
            >
              {t("catalog.authMethodLabel")}
            </label>
            <select
              id="filter-auth"
              value={authMethod}
              onChange={(e) => {
                updateQueryParams({ auth: e.target.value, page: 1 });
              }}
              className="mt-1 w-full min-h-[40px] rounded-lg border border-hairline bg-canvas px-3 py-1.5 text-sm text-ink"
            >
              <option value="">{t("catalog.allAuthMethods")}</option>
              {(meta?.auth_methods ?? []).map((method) => (
                <option key={method} value={method}>
                  {translateAuthMethod(t, method)}
                </option>
              ))}
            </select>
          </div>

          <div className="min-w-[140px] flex-1">
            <label
              htmlFor="filter-origin"
              className="block text-xs font-semibold text-stone"
            >
              {t("catalog.originLabel")}
            </label>
            <select
              id="filter-origin"
              value={originFilter}
              onChange={(e) => {
                updateQueryParams({ origin: e.target.value, page: 1 });
              }}
              className="mt-1 w-full min-h-[40px] rounded-lg border border-hairline bg-canvas px-3 py-1.5 text-sm text-ink"
            >
              <option value="">{t("catalog.allOrigins")}</option>
              <option value="official">{t("catalog.officialBadge")}</option>
              <option value="third_party">{t("catalog.thirdPartyBadge")}</option>
            </select>
          </div>

          <div className="min-w-[165px] flex-1">
            <label
              htmlFor="sort-apis"
              className="block text-xs font-semibold text-stone"
            >
              {t("catalog.sortLabel")}
            </label>
            <select
              id="sort-apis"
              value={sort}
              onChange={(e) => {
                updateQueryParams({ sort: e.target.value as SortOption, page: 1 });
              }}
              className="mt-1 w-full min-h-[40px] rounded-lg border border-hairline bg-canvas px-3 py-1.5 text-sm text-ink"
            >
              <option value="newest">{t("catalog.sortNewest")}</option>
              <option value="name">{t("catalog.sortName")}</option>
              <option value="rating">{t("catalog.sortRating")}</option>
              <option value="reliability">{t("catalog.sortReliability")}</option>
              <option value="rest_doctor">{t("catalog.sortRestDoctor")}</option>
            </select>
          </div>

          <div
            role="group"
            aria-label={t("catalog.viewModeLabel")}
            className="flex items-center rounded-xl border border-hairline bg-canvas p-1"
          >
            <button
              type="button"
              aria-pressed={layout === "grid"}
              aria-label={t("catalog.gridView")}
              onClick={() => updateQueryParams({ view: "grid" })}
              className={`inline-flex min-h-[36px] items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                layout === "grid"
                  ? "bg-cobalt text-white"
                  : "text-stone hover:text-ink"
              }`}
            >
              <LayoutGrid className="h-4 w-4" aria-hidden="true" />
              <span className="hidden sm:inline">{t("catalog.gridShort")}</span>
            </button>
            <button
              type="button"
              aria-pressed={layout === "list"}
              aria-label={t("catalog.listView")}
              onClick={() => updateQueryParams({ view: "list" })}
              className={`inline-flex min-h-[36px] items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                layout === "list"
                  ? "bg-cobalt text-white"
                  : "text-stone hover:text-ink"
              }`}
            >
              <List className="h-4 w-4" aria-hidden="true" />
              <span className="hidden sm:inline">{t("catalog.listShort")}</span>
            </button>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-hairline pt-3 text-xs text-stone">
          <div className="flex flex-wrap items-center gap-4">
            <p className="font-medium tabular-nums">
              {t("catalog.showingResults", { shown: apis.length, total })}
            </p>
            <label className="inline-flex cursor-pointer items-center gap-2 font-medium text-ink">
              <input
                type="checkbox"
                checked={verifiedOnly}
                onChange={(e) =>
                  updateQueryParams({
                    verified: e.target.checked ? "true" : null,
                    page: 1,
                  })
                }
                className="h-4 w-4 rounded border-hairline text-cobalt focus:ring-cobalt"
              />
              <span>{t("catalog.verifiedOnlyLabel")}</span>
            </label>
          </div>

          {hasActiveFilters && (
            <button
              type="button"
              onClick={resetFilters}
              className="inline-flex items-center gap-1 rounded-lg bg-canvas px-2.5 py-1 font-semibold text-cobalt hover:bg-cobalt-soft"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{t("catalog.clearFilters")}</span>
            </button>
          )}
        </div>
      </section>

      {/* Catalog Results / States */}
      {error && <ErrorBanner message={error} onRetry={fetchCatalog} />}

      {loading ? (
        <CatalogSkeleton />
      ) : apis.length === 0 && !error ? (
        <EmptyCatalogState
          onReset={hasActiveFilters ? resetFilters : undefined}
          searchQuery={q}
          canRequestMissing={Boolean(user)}
          requestingMissing={requestingMissing}
          requestedMissing={requestedMissing}
          onRequestMissing={handleRequestMissingApi}
        />
      ) : (
        <section aria-label="API directory results">
          {layout === "grid" ? (
            <div
              data-testid="catalog-results"
              data-layout="grid"
              className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3"
            >
              {apis.map((api) => (
                <ApiCard key={api.id} api={api} layout="grid" />
              ))}
            </div>
          ) : (
            <div
              data-testid="catalog-results"
              data-layout="list"
              className="space-y-4"
            >
              {apis.map((api) => (
                <ApiCard key={api.id} api={api} layout="list" />
              ))}
            </div>
          )}

          {totalPages > 1 && (
            <nav
              aria-label="Catalog pagination"
              className="mt-8 flex items-center justify-between rounded-2xl border border-hairline bg-surface px-4 py-3"
            >
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => updateQueryParams({ page: Math.max(1, page - 1) })}
                className="min-h-[38px] rounded-lg border border-hairline bg-canvas px-4 py-1.5 text-xs font-semibold text-ink disabled:opacity-40"
              >
                {t("catalog.previousPage")}
              </button>
              <span className="font-mono text-xs text-stone tabular-nums">
                {t("catalog.pageSummary", { page, totalPages })}
              </span>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => updateQueryParams({ page: Math.min(totalPages, page + 1) })}
                className="min-h-[38px] rounded-lg border border-hairline bg-canvas px-4 py-1.5 text-xs font-semibold text-ink disabled:opacity-40"
              >
                {t("catalog.nextPage")}
              </button>
            </nav>
          )}
        </section>
      )}
    </div>
  );
}
