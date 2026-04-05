import { initializeDashboard } from "./dashboard.js";
import { initializeTradingPanel } from "./trading_panel.js";
import { initializeSettingsPanel } from "./settings_panel.js";

document.addEventListener("DOMContentLoaded", () => {
  initializeDashboard();
  initializeTradingPanel();
  initializeSettingsPanel();
});
