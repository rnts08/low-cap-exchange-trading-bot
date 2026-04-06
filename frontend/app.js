import { initializeDashboard } from "./dashboard.js";
import { initializeTradingPanel } from "./trading_panel.js";
import { initializeSettingsPanel } from "./settings_panel.js";
import { startStatusStream } from "./status_stream.js";

document.addEventListener("DOMContentLoaded", () => {
  startStatusStream();
  initializeDashboard();
  initializeTradingPanel();
  initializeSettingsPanel();
});
