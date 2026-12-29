import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { ErrorBanner } from "../components/StateBlocks";
import { useAuth } from "../context/AuthContext";
import { useTranslation } from "../i18n";
import { ApiRequestError } from "../lib/apiClient";

export function OAuthCallbackPage() {
  const { provider = "" } = useParams<{ provider: string }>();
  const [searchParams] = useSearchParams();
  const { completeOAuth } = useAuth();
  const { t } = useTranslation();
  const navigate = useNavigate();

  const [error, setError] = useState<string | null>(null);
  const pendingAttemptRef = useRef<{ key: string; promise: Promise<unknown> } | null>(
    null
  );

  useEffect(() => {
    const code = searchParams.get("code");
    const state = searchParams.get("state");
    const errParam = searchParams.get("error_description") || searchParams.get("error");

    if (errParam) {
      setError(errParam);
      return;
    }

    if (
      (provider !== "google" && provider !== "github") ||
      !code ||
      !state
    ) {
      setError(t("auth.oauthMissingCode"));
      return;
    }

    const redirectUri = `${window.location.origin}/auth/callback/${provider}`;
    const attemptKey = `${provider}:${code}:${state}`;
    if (!pendingAttemptRef.current || pendingAttemptRef.current.key !== attemptKey) {
      pendingAttemptRef.current = {
        key: attemptKey,
        promise: completeOAuth(provider, code, state, redirectUri),
      };
    }

    let active = true;
    pendingAttemptRef.current.promise
      .then(() => {
        if (!active) return;
        let nextTarget = "/";
        try {
          nextTarget =
            window.sessionStorage.getItem("dalil_oauth_redirect") || "/";
          window.sessionStorage.removeItem("dalil_oauth_redirect");
        } catch {
          // Ignore storage restrictions
        }
        navigate(nextTarget, { replace: true });
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err instanceof ApiRequestError ? err.message : t("errors.unexpected")
        );
      });

    return () => {
      active = false;
    };
  }, [provider, searchParams, completeOAuth, navigate, t]);

  return (
    <div className="mx-auto max-w-md rounded-3xl border border-hairline bg-surface p-8 text-center space-y-4">
      {error ? (
        <>
          <ErrorBanner message={error} />
          <Link
            to="/auth"
            className="inline-flex text-xs font-semibold text-cobalt hover:underline"
          >
            {t("detail.backToCatalog")} / {t("nav.signIn")}
          </Link>
        </>
      ) : (
        <p role="status" className="text-sm font-semibold text-ink">
          {t("auth.oauthCompleting")}
        </p>
      )}
    </div>
  );
}
