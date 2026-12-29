import { useState } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AiSidePanel, type AiPanelTab } from "./components/AiSidePanel";
import { Header } from "./components/Header";
import { NotFoundState } from "./components/StateBlocks";
import { AuthProvider } from "./context/AuthContext";
import { I18nProvider, useTranslation } from "./i18n";
import { AdminPage } from "./pages/AdminPage";
import { ApiDetailPage } from "./pages/ApiDetailPage";
import { AuthPage } from "./pages/AuthPage";
import { CatalogPage } from "./pages/CatalogPage";
import { MissingApisPage } from "./pages/MissingApisPage";
import { MySubmissionsPage } from "./pages/MySubmissionsPage";
import { OAuthCallbackPage } from "./pages/OAuthCallbackPage";
import { PublishPage } from "./pages/PublishPage";

export function AppRoutes() {
  const { dir, t } = useTranslation();
  const [aiOpen, setAiOpen] = useState(false);
  const [aiTab, setAiTab] = useState<AiPanelTab>("goal");

  const openPanel = (tab: AiPanelTab = "goal") => {
    setAiTab(tab);
    setAiOpen(true);
  };

  return (
    <div dir={dir} className="min-h-screen flex flex-col bg-canvas text-ink">
      <Header onOpenAiPanel={() => openPanel("goal")} />
      <main
        id="main-content"
        className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 sm:py-8 lg:px-8"
      >
        <Routes>
          <Route path="/" element={<CatalogPage onOpenAiPanel={openPanel} />} />
          <Route path="/apis/:slug" element={<ApiDetailPage />} />
          <Route path="/missing-apis" element={<MissingApisPage />} />
          <Route path="/auth" element={<AuthPage />} />
          <Route path="/auth/callback/:provider" element={<OAuthCallbackPage />} />
          <Route path="/publish" element={<PublishPage />} />
          <Route path="/my-submissions" element={<MySubmissionsPage />} />
          <Route path="/admin" element={<AdminPage />} />
          <Route path="*" element={<NotFoundState />} />
        </Routes>
      </main>
      <AiSidePanel
        open={aiOpen}
        initialTab={aiTab}
        onClose={() => setAiOpen(false)}
      />
      <footer className="border-t border-hairline bg-surface py-5 text-center text-xs text-stone">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <span>
            {t("brand.name")} ({t("brand.arabic")}) — IT325 Web Services ·{" "}
            {t("brand.promise")}
          </span>
        </div>
      </footer>
    </div>
  );
}

export default function App() {
  return (
    <I18nProvider>
      <AuthProvider>
        <BrowserRouter>
          <AppRoutes />
        </BrowserRouter>
      </AuthProvider>
    </I18nProvider>
  );
}
