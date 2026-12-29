import type { ResultKind, TimeWindow } from "../types/api";

export type ProofTone = "emerald" | "cobalt" | "saffron" | "terracotta" | "neutral";

export function getProofTone(kind: ResultKind | null): ProofTone {
  switch (kind) {
    case "live_api_responded":
      return "emerald";
    case "documentation_reachable":
      return "cobalt";
    case "reachable_auth_required":
      return "saffron";
    case "error":
    case "timeout":
    case "blocked":
      return "terracotta";
    default:
      return "neutral";
  }
}

export function formatWindowDuration(window: TimeWindow | null): string | null {
  if (!window) return null;
  const seconds = window.window_seconds;
  if (seconds < 60) {
    return `${seconds}s window`;
  }
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) {
    return `${minutes}m window`;
  }
  const hours = Math.round(minutes / 60);
  if (hours < 48) {
    return `${hours}h window`;
  }
  const days = Math.round(hours / 24);
  return `${days}d window`;
}

export function formatUtcTimestamp(iso: string): string {
  try {
    return new Date(iso).toLocaleString("en-GB", {
      dateStyle: "medium",
      timeStyle: "short",
    });
  } catch {
    return iso;
  }
}
