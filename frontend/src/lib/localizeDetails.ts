import type { LanguageCode, TranslationKey } from "../i18n";
import type { CheckEntry, GitHubActivity, RestDoctorReport } from "../types/api";

type TranslateFn = (
  key: TranslationKey,
  vars?: Record<string, string | number>
) => string;

export function localizeRestDoctorSummary(
  t: TranslateFn,
  lang: LanguageCode,
  report: RestDoctorReport
): string | undefined {
  const raw = report.summary;
  if (!raw) return raw;
  if (raw.startsWith("Not scored: no official machine-readable OpenAPI")) {
    return t("restDoctor.notScoredNoSpec");
  }
  if (raw.startsWith("OpenAPI specification ready for static REST Doctor")) {
    return t("restDoctor.readyToRun");
  }
  if (lang === "en") return raw;

  const scoreMatch = raw.match(
    /Score (\d+)\/100 across \d+ static REST checks \((\d+) passed, (\d+) path\(s\), (\d+) operation\(s\)\)/
  );
  if (scoreMatch) {
    return t("restDoctor.summaryScore", {
      score: scoreMatch[1],
      passed: scoreMatch[2],
      paths: scoreMatch[3],
      ops: scoreMatch[4],
    });
  }
  return raw;
}

export function localizeRestDoctorReason(
  t: TranslateFn,
  lang: LanguageCode,
  reason: string
): string {
  if (reason.startsWith("Not scored: no official machine-readable OpenAPI")) {
    return t("restDoctor.notScoredNoSpec");
  }
  if (reason.startsWith("OpenAPI specification ready for static REST Doctor")) {
    return t("restDoctor.readyToRun");
  }
  if (lang === "en") return reason;

  if (reason === "All declared base, definition, and server URLs use https://.") {
    return t("restDoctor.reasonHttpsPass");
  }
  const httpsFail = reason.match(/^Non-HTTPS URL\(s\) found: (.+)\.$/);
  if (httpsFail) {
    return t("restDoctor.reasonHttpsFail", { urls: httpsFail[1] });
  }
  const statusPass = reason.match(
    /^All (\d+) operation\(s\) define 2xx(?:\/304)? responses and (\d+)\/(\d+) define 4xx\/5xx error codes\.$/
  );
  if (statusPass) {
    return t("restDoctor.reasonStatusPass", {
      ops: statusPass[1],
      errors: statusPass[2],
    });
  }
  const statusWarn = reason.match(
    /^(\d+)\/(\d+) operation\(s\) declare 2xx responses, but only (\d+)\/\d+ document 4xx\/5xx error responses\.$/
  );
  if (statusWarn) {
    return t("restDoctor.reasonStatusWarn", {
      ok: statusWarn[1],
      ops: statusWarn[2],
      errors: statusWarn[3],
    });
  }
  if (
    reason ===
    "Operations are missing standard 2xx and 4xx/5xx HTTP status declarations."
  ) {
    return t("restDoctor.reasonStatusFail");
  }
  const ctPass = reason.match(
    /^All (\d+) operation\(s\) declare explicit Content-Type media representations\.$/
  );
  if (ctPass) {
    return t("restDoctor.reasonCtPass", { ops: ctPass[1] });
  }
  const ctWarn = reason.match(
    /^Only (\d+)\/(\d+) operation\(s\) declare explicit Content-Type media types\.$/
  );
  if (ctWarn) {
    return t("restDoctor.reasonCtWarn", { ct: ctWarn[1], ops: ctWarn[2] });
  }
  const verbPass = reason.match(
    /^All (\d+) path\(s\) use noun-oriented naming without action verbs\.$/
  );
  if (verbPass) {
    return t("restDoctor.reasonVerbPass", { paths: verbPass[1] });
  }
  const verbFail = reason.match(
    /^Action verb\(s\) found in (\d+) path\(s\): (.+)\. Prefer HTTP methods on plural nouns\.$/
  );
  if (verbFail) {
    return t("restDoctor.reasonVerbFail", {
      count: verbFail[1],
      paths: verbFail[2],
    });
  }
  const safeGetPass = reason.match(
    /^Static inspection of (\d+) GET operation\(s\) found no state-changing semantics\.$/
  );
  if (safeGetPass) {
    return t("restDoctor.reasonSafeGetPass", { gets: safeGetPass[1] });
  }
  const safeGetFail = reason.match(
    /^Potentially state-changing GET operation\(s\): (.+)\. Use POST\/PATCH\/DELETE instead\.$/
  );
  if (safeGetFail) {
    return t("restDoctor.reasonSafeGetFail", { ops: safeGetFail[1] });
  }
  return reason;
}

export function localizeProofTested(
  t: TranslateFn,
  lang: LanguageCode,
  check: CheckEntry
): string {
  if (lang === "en") return check.what_tested;

  const vars = {
    method: check.http_method,
    url: check.target_url,
    status: check.status_code ?? "—",
    contentType: check.content_type || "unknown",
    latency: check.latency_ms ?? 0,
  };
  switch (check.result_kind) {
    case "live_api_responded":
      return t("proof.testedLive", vars);
    case "documentation_reachable":
      return t("proof.testedDocs", vars);
    case "reachable_auth_required":
      return t("proof.testedAuthRequired", vars);
    case "error":
      return check.status_code
        ? t("proof.testedHttpError", vars)
        : t("proof.testedNetworkError", vars);
    default:
      return t("proof.testedNetworkError", vars);
  }
}

const PASSPORT_EXACT_MAP: Record<string, TranslationKey> = {
  "Public endpoint; no authentication credentials required.": "passport.notesNone",
  "Send your API key in the request header from your backend server.": "passport.notesApiKey",
  "HTTP Basic authentication encodes credentials as base64(username:password).":
    "passport.notesBasic",
  "Sign request payloads with HMAC-SHA256 and include a fresh timestamp header.":
    "passport.notesHmac",
  "Obtain short-lived Bearer access tokens via OAuth 2.0 Authorization Code + PKCE.":
    "passport.notesOauth2",
  "Use HTTPS only even for unauthenticated endpoints to preserve transport integrity.":
    "passport.warnHttpsPublic",
  "Expect IP-based rate limiting on public endpoints; cache responses where appropriate.":
    "passport.warnRateLimit",
  "Never expose API keys in browser JavaScript, mobile binaries, or URL query strings.":
    "passport.warnNoFrontendKey",
  "Rotate keys periodically and store them in environment variables, not Git.":
    "passport.warnRotateKeys",
  "Base64 is encoding, NOT encryption — strictly require HTTPS (RFC 7617).":
    "passport.warnBase64NotEnc",
  "Prefer scoped API tokens or OAuth 2.0 over long-lived Basic passwords where supported.":
    "passport.warnPreferTokens",
  "Verify HMAC signatures using constant-time comparison (hmac.compare_digest) to prevent timing attacks.":
    "passport.warnHmacTiming",
  "Include a timestamp and reject stale requests to defend against replay attacks.":
    "passport.warnHmacReplay",
  "Use Authorization Code + PKCE (S256) with state & nonce; never use Implicit or Password grants (RFC 6749, RFC 9700).":
    "passport.warnPkceOnly",
  "Validate issuer, audience, and expiry on tokens, and transmit Bearer tokens over HTTPS only.":
    "passport.warnTokenClaims",
};

export function localizePassportText(
  t: TranslateFn,
  lang: LanguageCode,
  raw: string
): string {
  if (lang === "en") return raw;
  const key = PASSPORT_EXACT_MAP[raw.trim()];
  return key ? t(key) : raw;
}

export function localizeGithubProves(
  t: TranslateFn,
  lang: LanguageCode,
  gh: GitHubActivity | undefined
): string {
  if (!gh?.proves) return t("proof.githubNote");
  if (lang === "en" || gh.status !== "ok") return gh.proves;
  return t("proof.githubMaintained", {
    repo: gh.repo ?? "",
    days: gh.days_since_last_push ?? "?",
    stars: gh.stars ?? 0,
    status: gh.activity_status ?? "ok",
  });
}
