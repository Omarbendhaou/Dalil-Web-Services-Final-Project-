import { Compass, Flame, FolderKanban, Globe, LogOut, PlusCircle, ShieldCheck, Sparkles, UserCheck } from "lucide-react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { SUPPORTED_LANGUAGES, useTranslation, type LanguageCode } from "../i18n";
import { dalilApi } from "../lib/apiClient";

export function Header({ onOpenAiPanel }: { onOpenAiPanel?: () => void }) {
  const { user, logout } = useAuth();
  const { lang, setLang, t } = useTranslation();
  const navigate = useNavigate();

  const handleLanguageChange = (nextLang: LanguageCode) => {
    setLang(nextLang);
    if (user) {
      dalilApi.updateLanguage(nextLang).catch(() => {});
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/");
  };

  const navLinkClass = ({ isActive }: { isActive: boolean }) =>
    `inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
      isActive
        ? "bg-cobalt-soft text-cobalt"
        : "text-stone hover:bg-hairline/50 hover:text-ink"
    }`;

  return (
    <header className="sticky top-0 z-30 border-b border-hairline bg-surface/95 backdrop-blur">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:start-4 focus:top-3 focus:z-50 focus:rounded-md focus:bg-cobalt focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white"
      >
        {t("nav.skipToContent")}
      </a>

      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
        <Link
          to="/"
          className="flex items-center gap-2.5 text-ink no-underline"
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-cobalt text-white">
            <Compass className="h-5 w-5" aria-hidden="true" />
          </span>
          <span className="flex flex-col leading-tight">
            <span className="font-display text-lg font-bold tracking-tight">
              {t("brand.name")}{" "}
              <span className="text-cobalt font-semibold">{t("brand.arabic")}</span>
            </span>
            <span className="text-[11px] font-medium uppercase tracking-wider text-stone">
              {t("brand.tagline")}
            </span>
          </span>
        </Link>

        <nav aria-label="Main navigation" className="flex flex-wrap items-center gap-1.5">
          <NavLink to="/" end className={navLinkClass}>
            {t("nav.catalog")}
          </NavLink>
          <NavLink to="/missing-apis" className={navLinkClass}>
            <Flame className="h-4 w-4" aria-hidden="true" />
            {t("nav.missingApis")}
          </NavLink>
          <NavLink to="/publish" className={navLinkClass}>
            <PlusCircle className="h-4 w-4" aria-hidden="true" />
            {t("nav.publish")}
          </NavLink>
          {user && (
            <NavLink to="/my-submissions" className={navLinkClass}>
              <FolderKanban className="h-4 w-4" aria-hidden="true" />
              {t("nav.mySubmissions")}
            </NavLink>
          )}
          {user?.role === "admin" && (
            <NavLink to="/admin" className={navLinkClass}>
              <ShieldCheck className="h-4 w-4" aria-hidden="true" />
              {t("nav.admin")}
            </NavLink>
          )}
        </nav>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1 rounded-lg border border-hairline bg-canvas px-2 py-1">
            <Globe className="h-3.5 w-3.5 text-cobalt" aria-hidden="true" />
            <label htmlFor="header-lang-select" className="sr-only">
              {t("nav.languageLabel")}
            </label>
            <select
              id="header-lang-select"
              aria-label={t("nav.languageLabel")}
              value={lang}
              onChange={(e) => handleLanguageChange(e.target.value as LanguageCode)}
              className="min-h-[30px] bg-transparent text-xs font-semibold text-ink focus:outline-none"
            >
              {SUPPORTED_LANGUAGES.map((item) => (
                <option key={item.code} value={item.code}>
                  {item.nativeName}
                </option>
              ))}
            </select>
          </div>
          {onOpenAiPanel && (
            <button
              type="button"
              onClick={onOpenAiPanel}
              className="inline-flex min-h-[40px] items-center gap-1.5 rounded-lg border border-cobalt/30 bg-cobalt-soft px-3 py-1.5 text-xs font-semibold text-cobalt transition-colors hover:bg-cobalt hover:text-white"
            >
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{t("ai.openPanelButton")}</span>
            </button>
          )}
          {user ? (
            <div className="flex items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-hairline bg-canvas px-3 py-1.5 text-xs font-medium text-ink">
                <UserCheck className="h-3.5 w-3.5 text-cobalt" aria-hidden="true" />
                <span className="max-w-[150px] truncate">{user.email}</span>
                <span className="rounded bg-cobalt-soft px-1.5 py-0.5 font-mono text-[10px] uppercase text-cobalt">
                  {user.role}
                </span>
              </span>
              <button
                type="button"
                onClick={handleLogout}
                className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg border border-hairline bg-surface px-3 py-1.5 text-xs font-semibold text-ink hover:bg-canvas"
              >
                <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                {t("nav.signOut")}
              </button>
            </div>
          ) : (
            <Link
              to="/auth"
              className="inline-flex min-h-[40px] items-center rounded-lg bg-cobalt px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-cobalt-hover"
            >
              {t("nav.signIn")}
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}
