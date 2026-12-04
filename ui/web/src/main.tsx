import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";
import "./index.css";
import App from "./App";
import { BrandEntrance } from "./components/BrandEntrance";
import { DashboardReady } from "./components/DashboardReady";
import { SystemActionsProvider } from "./contexts/SystemActions";
import { I18nProvider } from "./i18n";
import { exposePluginSDK } from "./plugins";
import { ThemeProvider } from "./themes";
import { SCI_BASE_PATH } from "./lib/api";

// Pre-apply saved color mode before React renders to avoid a theme flash.
try {
  const savedMode = localStorage.getItem("sci-color-mode") === "light" ? "light" : "dark";
  document.documentElement.dataset.colorMode = savedMode;
  document.documentElement.dataset.boltzSkin = "true";
  document.documentElement.classList.toggle("dark", savedMode === "dark");
} catch {
  document.documentElement.dataset.colorMode = "dark";
  document.documentElement.dataset.boltzSkin = "true";
}

// Expose the plugin SDK before rendering so plugins loaded via <script>
// can access React, components, etc. immediately.
exposePluginSDK();

createRoot(document.getElementById("root")!, {
  onUncaughtError(error) {
    console.error("Dashboard rendering failed", error);
    window.dispatchEvent(new Event("sci:dashboard-error"));
  },
}).render(
  <BrowserRouter basename={SCI_BASE_PATH || undefined}>
    <I18nProvider>
      <ThemeProvider>
        <SystemActionsProvider>
          <BrandEntrance><App /><DashboardReady /></BrandEntrance>
        </SystemActionsProvider>
      </ThemeProvider>
    </I18nProvider>
  </BrowserRouter>,
);
