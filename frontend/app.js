import { initializeDashboard } from "./dashboard.js";
import { initializeTradingPanel } from "./trading_panel.js";
import { initializeSettingsPanel } from "./settings_panel.js";
import { initializeBalancesPage } from "./balances_page.js";
import { startStatusStream } from "./status_stream.js";

function initializeNavigation() {
  const mainPage = document.getElementById("main-page");
  const balancesPage = document.getElementById("balances-page");
  const aboutPage = document.getElementById("about-page");
  const navButtons = Array.from(document.querySelectorAll(".nav-button"));
  if (!mainPage || !balancesPage || !aboutPage || !navButtons.length) {
    return;
  }
  const pages = {
    main: mainPage,
    balances: balancesPage,
    about: aboutPage,
  };
  const showPage = (page) => {
    Object.entries(pages).forEach(([id, element]) => {
      if (id === page) {
        element.classList.remove("hidden-page");
      } else {
        element.classList.add("hidden-page");
      }
    });
    navButtons.forEach((button) => {
      button.classList.toggle("active", button.dataset.page === page);
    });
  };
  navButtons.forEach((button) => {
    button.addEventListener("click", () => showPage(button.dataset.page || "main"));
  });
  showPage("main");
}

document.addEventListener("DOMContentLoaded", () => {
  startStatusStream();
  initializeNavigation();
  initializeDashboard();
  initializeTradingPanel();
  initializeSettingsPanel();
  initializeBalancesPage();
});
