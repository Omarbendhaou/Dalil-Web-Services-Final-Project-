import { ArrowRight, Globe } from "lucide-react";
import { Link } from "react-router-dom";
import {
  translateCategory,
  translateEnvironment,
  translatePlatform,
  useTranslation,
} from "../i18n";
import { isSafeHttpUrl } from "../lib/apiClient";
import type { ApiEntry } from "../types/api";
import { ProofBadge } from "./ProofBadge";
import { RatingBadge } from "./RatingBadge";

interface ApiCardProps {
  api: ApiEntry;
  layout: "grid" | "list";
}

export function ApiCard({ api, layout }: ApiCardProps) {
  const { t } = useTranslation();
  const safeLogo = isSafeHttpUrl(api.logo_url) ? api.logo_url : null;
  const isSelfCheck = api.tags.includes("self-check");

  const metaBadges = (
    <div className="flex flex-wrap items-center gap-1.5 text-[11px] font-medium">
      <span className="rounded-md bg-canvas px-2 py-0.5 text-ink border border-hairline">
        {translateCategory(t, api.category)}
      </span>
      <span className="rounded-md bg-canvas px-2 py-0.5 text-stone border border-hairline">
        {translatePlatform(t, api.platform)} · {translateEnvironment(t, api.environment)}
      </span>
      <span
        className={`rounded-md px-2 py-0.5 font-semibold ${
          api.is_official
            ? "bg-cobalt-soft text-cobalt"
            : "bg-canvas text-stone border border-hairline"
        }`}
      >
        {api.is_official
          ? t("catalog.officialBadge")
          : t("catalog.thirdPartyBadge")}
      </span>
      {isSelfCheck && (
        <span className="rounded-md bg-emeraldProof-soft px-2 py-0.5 font-semibold text-emeraldProof">
          {t("catalog.selfCheckBadge")}
        </span>
      )}
      {!api.is_verified_source && (
        <span className="rounded-md bg-saffron-soft px-2 py-0.5 font-semibold text-saffron">
          {t("catalog.unverifiedNotice")}
        </span>
      )}
    </div>
  );

  if (layout === "list") {
    return (
      <article className="flex flex-col justify-between gap-4 rounded-2xl border border-hairline bg-surface p-5 transition-shadow hover:shadow-sm lg:flex-row lg:items-center">
        <div className="min-w-0 flex-1 space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-3">
              {safeLogo ? (
                <img
                  src={safeLogo}
                  alt=""
                  loading="lazy"
                  referrerPolicy="no-referrer"
                  className="h-9 w-9 rounded-lg border border-hairline object-contain bg-white p-1"
                />
              ) : (
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-hairline bg-canvas text-cobalt">
                  <Globe className="h-4 w-4" aria-hidden="true" />
                </span>
              )}
              <div>
                <h3 className="text-lg font-bold text-ink">
                  <Link
                    to={`/apis/${api.slug}`}
                    className="hover:text-cobalt hover:underline"
                  >
                    {api.name}
                  </Link>
                </h3>
              </div>
            </div>
            <RatingBadge avgRating={api.avg_rating} ratingCount={api.rating_count} />
          </div>

          {metaBadges}

          <p className="line-clamp-2 text-sm text-stone">{api.description}</p>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <ProofBadge
              resultKind={api.latest_result_kind}
              uptimePct={api.uptime_pct}
              avgLatencyMs={api.avg_latency_ms}
              checkCount={api.check_count}
              compact
            />
            <div className="flex flex-wrap gap-1.5">
              {api.tags.slice(0, 4).map((tag) => (
                <span
                  key={tag}
                  dir="ltr"
                  className="rounded-full bg-canvas px-2.5 py-0.5 font-mono text-[11px] text-stone border border-hairline"
                >
                  #{tag}
                </span>
              ))}
            </div>
          </div>
        </div>

        <div className="shrink-0">
          <Link
            to={`/apis/${api.slug}`}
            className="inline-flex min-h-[42px] items-center gap-1.5 rounded-xl bg-cobalt px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-cobalt-hover"
          >
            <span>{t("catalog.viewDetails")}</span>
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </div>
      </article>
    );
  }

  return (
    <article className="flex h-full flex-col justify-between rounded-2xl border border-hairline bg-surface p-5 transition-shadow hover:shadow-sm">
      <div className="space-y-3">
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-start gap-3">
            {safeLogo ? (
              <img
                src={safeLogo}
                alt=""
                loading="lazy"
                referrerPolicy="no-referrer"
                className="h-10 w-10 shrink-0 rounded-lg border border-hairline object-contain bg-white p-1"
              />
            ) : (
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-hairline bg-canvas text-cobalt">
                <Globe className="h-4 w-4" aria-hidden="true" />
              </span>
            )}
            <h3 className="text-lg font-bold leading-snug text-ink">
              <Link
                to={`/apis/${api.slug}`}
                className="hover:text-cobalt hover:underline"
              >
                {api.name}
              </Link>
            </h3>
          </div>
        </div>

        {metaBadges}

        <p className="line-clamp-3 text-sm leading-relaxed text-stone">
          {api.description}
        </p>

        {api.tags.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {api.tags.slice(0, 5).map((tag) => (
              <span
                key={tag}
                dir="ltr"
                className="rounded-full border border-hairline bg-canvas px-2.5 py-0.5 font-mono text-[11px] text-stone"
              >
                #{tag}
              </span>
            ))}
          </div>
        )}
      </div>

      <div className="mt-5 space-y-3 border-t border-hairline pt-4">
        <ProofBadge
          resultKind={api.latest_result_kind}
          uptimePct={api.uptime_pct}
          avgLatencyMs={api.avg_latency_ms}
          checkCount={api.check_count}
          compact
        />

        <div className="flex items-center justify-between gap-2">
          <RatingBadge avgRating={api.avg_rating} ratingCount={api.rating_count} />
          <Link
            to={`/apis/${api.slug}`}
            className="inline-flex min-h-[38px] items-center gap-1 text-xs font-semibold text-cobalt hover:underline"
          >
            <span>{t("catalog.viewDetails")}</span>
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </div>
      </div>
    </article>
  );
}
