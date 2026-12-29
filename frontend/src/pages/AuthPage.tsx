import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { ErrorBanner, SuccessBanner } from "../components/StateBlocks";
import { useAuth } from "../context/AuthContext";
import { useTranslation } from "../i18n";
import { ApiRequestError, dalilApi } from "../lib/apiClient";

export function AuthPage() {
  const { user, login, register, refreshUser } = useAuth();
  const { t } = useTranslation();
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const redirectTo =
    (location.state as { from?: string } | null)?.from || "/";
  const verifyToken = searchParams.get("verify_token");
  const resetToken = searchParams.get("reset_token");

  const [mode, setMode] = useState<"login" | "register" | "forgot" | "reset">(
    resetToken ? "reset" : "login"
  );
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [oauthBusy, setOauthBusy] = useState<"google" | "github" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const verifiedTokenRef = useRef<string | null>(null);

  useEffect(() => {
    if (resetToken) {
      setMode("reset");
    }
  }, [resetToken]);

  useEffect(() => {
    if (!verifyToken || verifiedTokenRef.current === verifyToken) return;
    verifiedTokenRef.current = verifyToken;
    dalilApi
      .confirmEmailVerification(verifyToken)
      .then(() => {
        setNotice(t("auth.emailVerifiedSuccess"));
        return refreshUser();
      })
      .catch((err) => {
        setError(
          err instanceof ApiRequestError ? err.message : t("errors.unexpected")
        );
      });
  }, [verifyToken, refreshUser, t]);

  const handleOAuthStart = async (provider: "google" | "github") => {
    setOauthBusy(provider);
    setError(null);
    try {
      const redirectUri = `${window.location.origin}/auth/callback/${provider}`;
      try {
        window.sessionStorage.setItem("dalil_oauth_redirect", redirectTo);
      } catch {
        // Ignore sessionStorage restrictions
      }
      const res = await dalilApi.startOAuth(provider, redirectUri);
      const parsedAuthUrl = new URL(res.authorization_url);
      if (parsedAuthUrl.protocol !== "https:") {
        throw new Error(t("errors.unexpected"));
      }
      window.location.assign(parsedAuthUrl.toString());
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
      setOauthBusy(null);
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setNotice(null);
    try {
      if (mode === "forgot") {
        await dalilApi.requestPasswordReset(email.trim());
        setNotice(t("auth.passwordResetRequested"));
        return;
      }
      if (mode === "reset" && resetToken) {
        await dalilApi.confirmPasswordReset(resetToken, password);
        setPassword("");
        setNotice(t("auth.passwordResetCompleted"));
        setMode("login");
        return;
      }
      if (mode === "login") {
        await login(email.trim(), password);
      } else {
        await register(email.trim(), password, fullName);
      }
      navigate(redirectTo, { replace: true });
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : t("errors.unexpected")
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-md rounded-3xl border border-hairline bg-surface p-6 shadow-sm sm:p-8">
      {user && !verifyToken && !resetToken ? (
        <div className="space-y-4 text-center">
          <h1 className="text-xl font-bold text-ink">
            {t("auth.alreadySignedInTitle", { email: user.email })}
          </h1>
          <p className="text-sm text-stone">{t("auth.alreadySignedInBody")}</p>
          <div className="flex flex-wrap justify-center gap-3 pt-2">
            <Link
              to="/"
              className="inline-flex min-h-[40px] items-center rounded-xl bg-cobalt px-4 py-2 text-xs font-semibold text-white hover:bg-cobalt-hover"
            >
              {t("detail.backToCatalog")}
            </Link>
            <Link
              to="/my-submissions"
              className="inline-flex min-h-[40px] items-center rounded-xl border border-hairline bg-canvas px-4 py-2 text-xs font-semibold text-ink hover:bg-hairline/40"
            >
              {t("nav.mySubmissions")}
            </Link>
          </div>
        </div>
      ) : (
        <>
          <h1 className="text-2xl font-bold text-ink">{t("auth.title")}</h1>
          <p className="mt-2 text-sm text-stone">{t("auth.subtitle")}</p>

      <div
        role="tablist"
        aria-label="Authentication mode"
        className="mt-6 grid grid-cols-2 gap-2 rounded-xl border border-hairline bg-canvas p-1"
      >
        <button
          type="button"
          role="tab"
          aria-selected={mode === "login"}
          onClick={() => {
            setMode("login");
            setError(null);
            setNotice(null);
          }}
          className={`min-h-[38px] rounded-lg text-xs font-semibold transition-colors ${
            mode === "login" ? "bg-cobalt text-white" : "text-stone hover:text-ink"
          }`}
        >
          {t("auth.signInTab")}
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={mode === "register"}
          onClick={() => {
            setMode("register");
            setError(null);
            setNotice(null);
          }}
          className={`min-h-[38px] rounded-lg text-xs font-semibold transition-colors ${
            mode === "register"
              ? "bg-cobalt text-white"
              : "text-stone hover:text-ink"
          }`}
        >
          {t("auth.registerTab")}
        </button>
      </div>

      {notice && (
        <div className="mt-4">
          <SuccessBanner message={notice} />
        </div>
      )}
      {error && (
        <div className="mt-4">
          <ErrorBanner message={error} />
        </div>
      )}

      {mode === "forgot" && (
        <p className="mt-4 text-xs text-stone">
          {t("auth.forgotPasswordSubtitle")}
        </p>
      )}
      {mode === "reset" && (
        <p className="mt-4 text-xs font-semibold text-ink">
          {t("auth.resetPasswordTitle")}
        </p>
      )}

      <form onSubmit={handleSubmit} className="mt-5 space-y-4">
        {mode === "register" && (
          <div>
            <label
              htmlFor="auth-full-name"
              className="block text-xs font-semibold text-ink"
            >
              {t("auth.fullNameLabel")}
            </label>
            <input
              id="auth-full-name"
              type="text"
              autoComplete="name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="mt-1 w-full min-h-[42px] rounded-xl border border-hairline bg-canvas px-3 py-2 text-sm text-ink"
            />
          </div>
        )}

        {mode !== "reset" && (
          <div>
            <label
              htmlFor="auth-email"
              className="block text-xs font-semibold text-ink"
            >
              {t("auth.emailLabel")}
            </label>
            <input
              id="auth-email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="mt-1 w-full min-h-[42px] rounded-xl border border-hairline bg-canvas px-3 py-2 text-sm text-ink"
            />
          </div>
        )}

        {mode !== "forgot" && (
          <div>
            <div className="flex items-center justify-between gap-2">
              <label
                htmlFor="auth-password"
                className="block text-xs font-semibold text-ink"
              >
                {t("auth.passwordLabel")}
              </label>
              {mode === "login" && (
                <button
                  type="button"
                  onClick={() => {
                    setMode("forgot");
                    setError(null);
                    setNotice(null);
                  }}
                  className="text-xs font-semibold text-cobalt hover:underline"
                >
                  {t("auth.forgotPasswordLink")}
                </button>
              )}
            </div>
            <input
              id="auth-password"
              type="password"
              required
              autoComplete={mode === "login" ? "current-password" : "new-password"}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1 w-full min-h-[42px] rounded-xl border border-hairline bg-canvas px-3 py-2 text-sm text-ink"
            />
            {(mode === "register" || mode === "reset") && (
              <p className="mt-1 text-xs text-stone">{t("auth.passwordHint")}</p>
            )}
          </div>
        )}

        <button
          type="submit"
          disabled={submitting || oauthBusy !== null}
          className="w-full min-h-[44px] rounded-xl bg-cobalt px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-cobalt-hover disabled:opacity-50"
        >
          {submitting
            ? t("auth.submitting")
            : mode === "login"
              ? t("auth.signInButton")
              : mode === "register"
                ? t("auth.registerButton")
                : mode === "forgot"
                  ? t("auth.sendResetButton")
                  : t("auth.resetPasswordButton")}
        </button>

        {(mode === "forgot" || mode === "reset") && (
          <button
            type="button"
            onClick={() => {
              setMode("login");
              setError(null);
            }}
            className="w-full text-center text-xs font-semibold text-stone hover:text-ink hover:underline"
          >
            {t("auth.backToSignIn")}
          </button>
        )}
      </form>

      <div className="mt-6 border-t border-hairline pt-5 space-y-3">
        <p className="text-center text-xs font-semibold text-stone">
          {t("auth.orContinueWith")}
        </p>
        <div className="grid gap-2.5 sm:grid-cols-2">
          <button
            type="button"
            disabled={oauthBusy !== null}
            onClick={() => handleOAuthStart("google")}
            className="min-h-[42px] rounded-xl border border-hairline bg-canvas px-3 py-2 text-xs font-semibold text-ink hover:bg-hairline/50 disabled:opacity-50"
          >
            {oauthBusy === "google"
              ? t("auth.submitting")
              : t("auth.continueWithGoogle")}
          </button>
          <button
            type="button"
            disabled={oauthBusy !== null}
            onClick={() => handleOAuthStart("github")}
            className="min-h-[42px] rounded-xl border border-hairline bg-canvas px-3 py-2 text-xs font-semibold text-ink hover:bg-hairline/50 disabled:opacity-50"
          >
            {oauthBusy === "github"
              ? t("auth.submitting")
              : t("auth.continueWithGitHub")}
          </button>
        </div>
      </div>
        </>
      )}
    </div>
  );
}
