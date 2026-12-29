import { useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { ErrorBanner } from "../components/StateBlocks";
import { useAuth } from "../context/AuthContext";
import { useTranslation } from "../i18n";
import { ApiRequestError, dalilApi } from "../lib/apiClient";

export function AuthPage() {
  const { login, register } = useAuth();
  const { t } = useTranslation();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTo =
    (location.state as { from?: string } | null)?.from || "/";

  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [oauthBusy, setOauthBusy] = useState<"google" | "github" | null>(null);
  const [error, setError] = useState<string | null>(null);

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
    try {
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

      {error && (
        <div className="mt-4">
          <ErrorBanner message={error} />
        </div>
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

        <div>
          <label
            htmlFor="auth-password"
            className="block text-xs font-semibold text-ink"
          >
            {t("auth.passwordLabel")}
          </label>
          <input
            id="auth-password"
            type="password"
            required
            autoComplete={mode === "login" ? "current-password" : "new-password"}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="mt-1 w-full min-h-[42px] rounded-xl border border-hairline bg-canvas px-3 py-2 text-sm text-ink"
          />
          {mode === "register" && (
            <p className="mt-1 text-xs text-stone">{t("auth.passwordHint")}</p>
          )}
        </div>

        <button
          type="submit"
          disabled={submitting || oauthBusy !== null}
          className="w-full min-h-[44px] rounded-xl bg-cobalt px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-cobalt-hover disabled:opacity-50"
        >
          {submitting
            ? t("auth.submitting")
            : mode === "login"
              ? t("auth.signInButton")
              : t("auth.registerButton")}
        </button>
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
    </div>
  );
}
