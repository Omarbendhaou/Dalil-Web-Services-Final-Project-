import { Star } from "lucide-react";
import { useTranslation } from "../i18n";

interface RatingBadgeProps {
  avgRating: number | null;
  ratingCount: number;
}

export function RatingBadge({ avgRating, ratingCount }: RatingBadgeProps) {
  const { t } = useTranslation();

  if (avgRating === null || ratingCount === 0) {
    return (
      <span className="inline-flex items-center gap-1 text-xs font-medium text-stone">
        <Star className="h-3.5 w-3.5 text-hairline" aria-hidden="true" />
        <span>{t("catalog.noRatingsYet")}</span>
      </span>
    );
  }

  return (
    <span className="inline-flex items-center gap-1 text-xs font-semibold text-ink tabular-nums">
      <Star
        className="h-3.5 w-3.5 fill-saffron text-saffron"
        aria-hidden="true"
      />
      <span>{avgRating.toFixed(1)}</span>
      <span className="font-normal text-stone">({ratingCount})</span>
    </span>
  );
}
