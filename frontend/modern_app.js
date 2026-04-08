import { initializeDashboard, refreshDashboard } from "./dashboard.js";
import { initializeTradingPanel, refreshTradingPanel } from "./trading_panel.js";
import { initializeSettingsPanel, refreshSettingsPanel } from "./settings_panel.js";
import { initializeBalancesPage, renderBalancesPage } from "./balances_page.js";
import { startStatusStream, subscribeStatus, refreshStatus, getLatestStatus } from "./status_stream.js";

function initializeNavigation() {
  const navButtons = document.querySelectorAll("#mainNav .nav-link");
  const tabPanes = document.querySelectorAll("#mainContent .tab-pane");
  
  if (!navButtons.length || !tabPanes.length) {
    return;
  }

  const pages = {
    dashboard: document.getElementById("dashboard"),
    trading: document.getElementById("trading"),
    balances: document.getElementById("balances"),
    settings: document.getElementById("settings"),
    about: document.getElementById("about"),
  };

  const showPage = (page) => {
    tabPanes.forEach((pane) => pane.classList.remove("show", "active"));
    navButtons.forEach((btn) => btn.classList.remove("active"));
    
    if (pages[page]) {
      pages[page].classList.add("show", "active");
    }
    const activeBtn = document.querySelector(`#mainNav .nav-link[data-page="${page}"]`);
    if (activeBtn) {
      activeBtn.classList.add("active");
    }

    if (page === "dashboard") {
      refreshDashboard(getLatestStatus());
    } else if (page === "trading") {
      refreshTradingPanel(getLatestStatus());
    } else if (page === "balances") {
      renderBalancesPage(getLatestStatus());
    } else if (page === "settings") {
      refreshSettingsPanel();
    }
  };

  navButtons.forEach((button) => {
    button.addEventListener("click", () => showPage(button.dataset.page || "dashboard"));
  });

  showPage("dashboard");
}

function updateApiStatus(status) {
  const statusEl = document.getElementById("api-status");
  if (!statusEl) return;
  
  if (status) {
    statusEl.className = "api-status online";
    statusEl.innerHTML = '<i class="fas fa-circle text-success me-1"></i><span>Connected</span>';
  } else {
    statusEl.className = "api-status offline";
    statusEl.innerHTML = '<i class="fas fa-circle text-danger me-1"></i><span>Offline</span>';
  }
}

function initializeDashboardGrid() {
  const grid = document.getElementById("dashboard-grid");
  if (!grid) return;
  
  grid.innerHTML = `
    <div class="col-12 col-md-6 col-lg-4">
      <div class="card-custom card h-100" id="mode-control"></div>
    </div>
    <div class="col-12 col-md-6 col-lg-4">
      <div class="card-custom card h-100" id="training-progress"></div>
    </div>
    <div class="col-12 col-md-6 col-lg-4">
      <div class="card-custom card h-100" id="training-outcome"></div>
    </div>
    <div class="col-12 col-md-6 col-lg-4">
      <div class="card-custom card h-100" id="cycle-health"></div>
    </div>
    <div class="col-12 col-md-6 col-lg-4">
      <div class="card-custom card h-100" id="exchange-coverage"></div>
    </div>
    <div class="col-12 col-md-6 col-lg-4">
      <div class="card-custom card h-100" id="analytics-summary"></div>
    </div>
    <div class="col-12 col-md-6 col-lg-4">
      <div class="card-custom card h-100" id="pnl-summary"></div>
    </div>
    <div class="col-12 col-md-6 col-lg-4">
      <div class="card-custom card h-100" id="balance-history"></div>
    </div>
    <div class="col-12 col-md-6 col-lg-4">
      <div class="card-custom card h-100" id="algorithm-fit"></div>
    </div>
    <div class="col-12">
      <div class="card-custom card" id="audit-log"></div>
    </div>
  `;
}

document.addEventListener("DOMContentLoaded", () => {
  startStatusStream();
  initializeNavigation();
  initializeDashboardGrid();
  initializeDashboard();
  initializeTradingPanel();
  initializeSettingsPanel();
  initializeBalancesPage();
  
  subscribeStatus((status) => updateApiStatus(status));
});
