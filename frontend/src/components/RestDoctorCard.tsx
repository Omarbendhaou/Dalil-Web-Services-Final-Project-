import {
  AlertTriangle,
  CheckCircle2,
  RefreshCw,
  Stethoscope,
  XCircle,
} from "lucide-react";
import { useState } from "react";
import { translateRestDoctorCheckLabel, useTranslation } from "../i18n";
import { ApiRequestError, dalilApi } from "../lib/apiClient";
import type { RestDoctorCheckItem, RestDoctorReport } from "../types/api";
import { ErrorBanner } from "./StateBlocks";

interface RestDoctorCardProps {
  slug: string;
  report: RestDoctorReport;
  canRun: boolean;
  onUpdated: (report: RestDoctorReport) => void;
}

function CheckStatusIcon({ status }: { status: RestDoctorCheckItem["status"] }) {
  if (status === "pass") {
    return <CheckCircle2 className="h-4 w-4 shrink-0 text-emeraldProof" aria-hidden="true" />;
  }
  if (status === "warn") {
    return <AlertTriangle className="h-4 w-4 shrink-0 text-saffron" aria-hidden="true" />;
  }
  return <XCircle className="h-4 w-4 shrink-0 text-terracotta" aria-hidden="true" />;
}

export function RestDoctorCard({
  slug,
  report,
  canRun,
  onUpdated,
}: RestDoctorCardProps) {
  const { t } = useTranslation();
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleRun = async () => {
    setRunning(true);
    setError(null);
    try {
      const res = await dalilApi.runRestDoctor(slug);
      onUpdated(res.rest_doctor_report);
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setRunning(false);
    }
  };

  const score = typeof report.score === "number" ? report.score : null;
  const maxScore = report.max_score ?? 100;
  const checks = Array.isArray(report.checks) ? report.checks : [];
  const reasons = Array.isArray(report.reasons) ? report.reasons : [];

  const scoreBadgeClass =
    score === null
      ? "border-hairline bg-canvas text-stone"
      : score >= 80
        ? "border-emeraldProof/30 bg-emeraldProof-soft text-emeraldProof"
        : score >= 50
          ? "border-saffron/30 bg-saffron-soft text-saffron"
          : "border-terracotta/30 bg-terracotta-soft text-terracotta";

  const summaryText =
    report.summary?.startsWith("Not scored: no official machine-readable OpenAPI")
      ? t("restDoctor.notScoredNoSpec")
      : report.summary?.startsWith("OpenAPI specification ready for static REST Doctor")
        ? t("restDoctor.readyToRun")
        : report.summary;

  return (
    <section
      aria-labelledby="rest-doctor-heading"
      className="rounded-2xl border border-hairline bg-surface p-5 sm:p-6 space-y-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-2.5">
          <Stethoscope className="mt-0.5 h-5 w-5 shrink-0 text-cobalt" aria-hidden="true" />
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 id="rest-doctor-heading" className="text-xl font-bold text-ink">
                {t("restDoctor.title")}
              </h2>
              <span
                className={`rounded-full border px-3 py-0.5 font-mono text-xs font-bold tabular-nums ${scoreBadgeClass}`}
              >
                {score === null
                  ? t("restDoctor.notScoredBadge")
                  : t("restDoctor.scoreLabel", { score, max: maxScore })}
              </span>
            </div>
            <p className="mt-1 text-sm text-stone">{t("restDoctor.subtitle")}</p>
          </div>
        </div>

        {canRun && (
          <button
            type="button"
            disabled={running}
            onClick={handleRun}
            className="inline-flex min-h-[38px] items-center gap-1.5 rounded-xl border border-cobalt/30 bg-cobalt-soft px-3.5 py-1.5 text-xs font-semibold text-cobalt hover:bg-cobalt hover:text-white disabled:opacity-50"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${running ? "animate-spin" : ""}`}
              aria-hidden="true"
            />
            <span>
              {running ? t("restDoctor.running") : t("restDoctor.runButton")}
            </span>
          </button>
        )}
      </div>

      {error && <ErrorBanner message={error} />}

      {summaryText && (
        <p className="rounded-xl border border-hairline bg-canvas px-4 py-3 text-xs font-medium text-ink">
          {summaryText}
        </p>
      )}

      {checks.length > 0 ? (
        <ul className="space-y-2.5">
          {checks.map((chk) => (
            <li
              key={chk.id}
              className="flex items-start justify-between gap-3 rounded-xl border border-hairline bg-canvas p-3.5 text-xs"
            >
              <div className="flex items-start gap-2.5">
                <CheckStatusIcon status={chk.status} />
                <div>
                  <p className="font-bold text-ink">
                    {translateRestDoctorCheckLabel(t, chk.id, chk.label)}
                  </p>
                  <p className="mt-0.5 text-stone">{chk.reason}</p>
                </div>
              </div>
              <span className="shrink-0 font-mono font-semibold text-ink tabular-nums">
                {chk.points}/{chk.max_points}
              </span>
            </li>
          ))}
        </ul>
      ) : (
        reasons.length > 0 && (
          <ul className="list-disc space-y-1 ps-5 text-xs text-stone">
            {reasons.map((r, idx) => (
              <li key={idx}>
                {r.startsWith("Not scored: no official machine-readable OpenAPI")
                  ? t("restDoctor.notScoredNoSpec")
                  : r.startsWith("OpenAPI specification ready for static REST Doctor")
                    ? t("restDoctor.readyToRun")
                    : r}
              </li>
            ))}
          </ul>
        )
      )}
    </section>
  );
}
