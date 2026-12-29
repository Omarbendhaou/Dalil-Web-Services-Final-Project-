import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  Clock,
  HelpCircle,
  Lock,
  XCircle,
} from "lucide-react";
import { useTranslation } from "../i18n";
import { getProofTone, type ProofTone } from "../lib/proofFormat";
import type { ResultKind } from "../types/api";

interface ProofBadgeProps {
  resultKind: ResultKind | null;
  uptimePct: number | null;
  avgLatencyMs?: number | null;
  checkCount: number;
  compact?: boolean;
}

const TONE_CLASSES: Record<ProofTone, string> = {
  emerald: "bg-emeraldProof-soft text-emeraldProof border-emeraldProof/25",
  cobalt: "bg-cobalt-soft text-cobalt border-cobalt/25",
  saffron: "bg-saffron-soft text-saffron border-saffron/25",
  terracotta: "bg-terracotta-soft text-terracotta border-terracotta/25",
  neutral: "bg-canvas text-stone border-hairline",
};

function ProofIcon({ kind }: { kind: ResultKind | null }) {
  const cls = "h-3.5 w-3.5 shrink-0";
  switch (kind) {
    case "live_api_responded":
      return <CheckCircle2 className={cls} aria-hidden="true" />;
    case "documentation_reachable":
      return <BookOpen className={cls} aria-hidden="true" />;
    case "reachable_auth_required":
      return <Lock className={cls} aria-hidden="true" />;
    case "timeout":
      return <Clock className={cls} aria-hidden="true" />;
    case "error":
      return <XCircle className={cls} aria-hidden="true" />;
    case "blocked":
      return <AlertTriangle className={cls} aria-hidden="true" />;
    default:
      return <HelpCircle className={cls} aria-hidden="true" />;
  }
}

export function ProofBadge({
  resultKind,
  uptimePct,
  avgLatencyMs,
  checkCount,
  compact = false,
}: ProofBadgeProps) {
  const { t } = useTranslation();
  const tone = getProofTone(resultKind);

  const label = (() => {
    switch (resultKind) {
      case "live_api_responded":
        return t("proof.liveApiResponded");
      case "documentation_reachable":
        return t("proof.documentationReachable");
      case "reachable_auth_required":
        return t("proof.reachableAuthRequired");
      case "timeout":
        return t("proof.timeout");
      case "error":
        return t("proof.error");
      case "blocked":
        return t("proof.blocked");
      default:
        return t("proof.unchecked");
    }
  })();

  const metricText =
    resultKind === "documentation_reachable"
      ? t("proof.docsNoUptime")
      : uptimePct !== null
        ? t("proof.uptimeStat", { pct: uptimePct })
        : null;

  return (
    <div className="flex flex-wrap items-center gap-2">
      <span
        className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-semibold ${TONE_CLASSES[tone]}`}
      >
        <ProofIcon kind={resultKind} />
        <span>{label}</span>
      </span>

      {metricText && (
        <span className="font-mono text-xs text-stone tabular-nums">
          {metricText}
        </span>
      )}

      {!compact && avgLatencyMs !== null && avgLatencyMs !== undefined && (
        <span className="font-mono text-xs text-stone tabular-nums">
          · {t("proof.latencyStat", { ms: avgLatencyMs })}
        </span>
      )}

      {!compact && checkCount > 0 && (
        <span className="font-mono text-xs text-stone tabular-nums">
          · {t("proof.checksSummary", { count: checkCount })}
        </span>
      )}
    </div>
  );
}
