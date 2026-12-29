import { AlertCircle, CheckCircle2, SearchX } from "lucide-react";
import { Link } from "react-router-dom";
import { useTranslation } from "../i18n";

export function CatalogSkeleton({ count = 6 }: { count?: number }) {
  const { t } = useTranslation();
  return (
    <div
      role="status"
      aria-busy="true"
      aria-label={t("catalog.loadingLabel")}
      className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3"
    >
      <span className="sr-only">{t("catalog.loadingLabel")}</span>
      {Array.from({ length: count }).map((_, idx) => (
        <div
          key={idx}
          className="h-64 animate-pulse rounded-2xl border border-hairline bg-surface p-5"
        >
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-lg bg-hairline/70" />
            <div className="h-5 w-2/3 rounded bg-hairline/70" />
          </div>
          <div className="mt-4 flex gap-2">
            <div className="h-5 w-24 rounded bg-hairline/60" />
            <div className="h-5 w-20 rounded bg-hairline/60" />
          </div>
          <div className="mt-4 space-y-2">
            <div className="h-3.5 w-full rounded bg-hairline/50" />
            <div className="h-3.5 w-5/6 rounded bg-hairline/50" />
            <div className="h-3.5 w-3/4 rounded bg-hairline/50" />
          </div>
          <div className="mt-8 h-6 w-1/2 rounded-full bg-hairline/60" />
        </div>
      ))}
    </div>
  );
}

export function ErrorBanner({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  const { t } = useTranslation();
  return (
    <div
      role="alert"
      className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-terracotta/30 bg-terracotta-soft px-4 py-3.5 text-sm text-terracotta"
    >
      <div className="flex items-center gap-2.5">
        <AlertCircle className="h-5 w-5 shrink-0" aria-hidden="true" />
        <p className="font-medium">{message}</p>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="min-h-[36px] rounded-lg border border-terracotta/30 bg-white px-3 py-1.5 text-xs font-semibold text-terracotta hover:bg-canvas"
        >
          {t("errors.retry")}
        </button>
      )}
    </div>
  );
}

export function SuccessBanner({ message }: { message: string }) {
  return (
    <div
      role="status"
      className="flex items-center gap-2.5 rounded-2xl border border-emeraldProof/30 bg-emeraldProof-soft px-4 py-3.5 text-sm font-medium text-emeraldProof"
    >
      <CheckCircle2 className="h-5 w-5 shrink-0" aria-hidden="true" />
      <p>{message}</p>
    </div>
  );
}

export function EmptyCatalogState({
  onReset,
  searchQuery,
  canRequestMissing,
  requestingMissing,
  requestedMissing,
  onRequestMissing,
}: {
  onReset?: () => void;
  searchQuery?: string;
  canRequestMissing?: boolean;
  requestingMissing?: boolean;
  requestedMissing?: boolean;
  onRequestMissing?: () => void;
}) {
  const { t } = useTranslation();
  const hasSearch = Boolean(searchQuery && searchQuery.trim().length >= 3);

  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-hairline bg-surface px-6 py-14 text-center">
      <span className="flex h-12 w-12 items-center justify-center rounded-full bg-canvas text-stone">
        <SearchX className="h-6 w-6" aria-hidden="true" />
      </span>
      <h3 className="mt-4 text-lg font-bold text-ink">{t("catalog.emptyTitle")}</h3>
      <p className="mt-1 max-w-md text-sm text-stone">
        {t("catalog.emptyDescription")}
      </p>
      {requestedMissing && (
        <p className="mt-3 rounded-xl border border-emeraldProof/30 bg-emeraldProof-soft px-4 py-2 text-xs font-medium text-emeraldProof">
          {t("missingApis.zeroResultLogged")}{" "}
          <Link to="/missing-apis" className="font-bold underline">
            {t("missingApis.viewBoardLink")} →
          </Link>
        </p>
      )}
      <div className="mt-5 flex flex-wrap items-center justify-center gap-3">
        {hasSearch && !requestedMissing && (
          canRequestMissing && onRequestMissing ? (
            <button
              type="button"
              disabled={requestingMissing}
              onClick={onRequestMissing}
              className="min-h-[40px] rounded-xl border border-saffron/40 bg-saffron-soft px-4 py-2 text-xs font-semibold text-saffron hover:bg-saffron hover:text-white disabled:opacity-50"
            >
              {requestingMissing
                ? t("missingApis.requesting")
                : t("missingApis.requestThisButton")}
            </button>
          ) : (
            <Link
              to="/auth"
              state={{ from: "/" }}
              className="inline-flex min-h-[40px] items-center rounded-xl border border-cobalt/30 bg-cobalt-soft px-4 py-2 text-xs font-semibold text-cobalt hover:bg-cobalt hover:text-white"
            >
              {t("missingApis.signInToRequest")}
            </Link>
          )
        )}
        {onReset && (
          <button
            type="button"
            onClick={onReset}
            className="min-h-[40px] rounded-xl bg-cobalt px-4 py-2 text-xs font-semibold text-white hover:bg-cobalt-hover"
          >
            {t("catalog.clearFilters")}
          </button>
        )}
      </div>
    </div>
  );
}

export function NotFoundState() {
  const { t } = useTranslation();
  return (
    <section
      aria-labelledby="not-found-heading"
      className="mx-auto max-w-xl rounded-3xl border border-hairline bg-surface px-6 py-14 text-center shadow-sm"
    >
      <p className="font-mono text-3xl font-bold text-cobalt">404</p>
      <h1 id="not-found-heading" className="mt-2 text-2xl font-bold text-ink">
        {t("errors.notFoundTitle")}
      </h1>
      <p className="mt-2 text-sm text-stone">{t("errors.notFoundBody")}</p>
      <Link
        to="/"
        className="mt-6 inline-flex min-h-[42px] items-center rounded-xl bg-cobalt px-5 py-2.5 text-sm font-semibold text-white hover:bg-cobalt-hover"
      >
        {t("detail.backToCatalog")}
      </Link>
    </section>
  );
}
