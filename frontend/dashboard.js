const API_URL = "/api/status";

function formatDecimal(value) {
  const numeric = Number(value);
  if (Number.isFinite(numeric)) {
    return numeric.toFixed(8);
  }
  return value ?? "--";
}

async function fetchStatus() {
  try {
    const resp = await fetch(API_URL);
    if (!resp.ok) {
      throw new Error(`Status ${resp.status}`);
    }
    return resp.json();
  } catch (error) {
    console.warn("Dashboard status fetch failed", error);
    return null;
  }
}

function renderBalanceSummary(target, status) {
  const balances = status?.balances ?? {};
  target.innerHTML = `
    <div class="balance-card">
      <h2>Balances</h2>
      <p>USDT: ${formatDecimal(balances.USDT ?? "--")}</p>
      <p>NEX: ${formatDecimal(balances.NEX ?? "--")}</p>
      <p>Mode: ${status?.mode ?? "unknown"}</p>
    </div>
  `;
}

function renderCharts(target, status) {
  const snapshotCount = status?.snapshots?.length ?? 0;
  target.innerHTML = `
    <h3>Portfolio Snapshot Count</h3>
    <p>${snapshotCount} snapshots stored</p>
    <div class="chart">Corrections: ${snapshotCount ? "active" : "warming up"}</div>
  `;
}

function renderTrainingProgress(target, status) {
  const avgSlippageRaw = status?.analytics?.find((row) => row.metric === "avg_slippage")?.value;
  const avgSlippage = Number(avgSlippageRaw) || 0;
  target.innerHTML = `
    <h3>Training Progress</h3>
    <progress value="${avgSlippage}" max="100"></progress>
    <p>Average slippage: ${avgSlippageRaw ? formatDecimal(avgSlippageRaw) : "n/a"}</p>
  `;
}

function renderAuditLog(target, status) {
  const actions = status?.recent_actions ?? [];
  const items = actions
    .map(
      (action) =>
        `<li>${action.timestamp} – <strong>${action.action}</strong> ${JSON.stringify(action.detail)}</li>`,
    )
    .join("");
  target.innerHTML = `
    <h3>Audit Log</h3>
    <ul>${items || "<li>No actions recorded yet.</li>"}</ul>
  `;
}

export async function initializeDashboard() {
  const dashboard = document.getElementById("dashboard");
  if (!dashboard) return;
  dashboard.innerHTML = `
    <div id="balance-summary"></div>
    <div id="portfolio-chart"></div>
    <div id="training-progress"></div>
    <div id="audit-log" class="audit-log"></div>
  `;
  const status = await fetchStatus();
  const summaryTarget = document.getElementById("balance-summary");
  const chartTarget = document.getElementById("portfolio-chart");
  const progressTarget = document.getElementById("training-progress");
  const auditTarget = document.getElementById("audit-log");
  renderBalanceSummary(summaryTarget, status);
  renderCharts(chartTarget, status);
  renderTrainingProgress(progressTarget, status);
  renderAuditLog(auditTarget, status);

  const statusEl = document.getElementById("api-status");
  if (statusEl) {
    statusEl.textContent = status ? "API Status: Connected" : "API Status: offline";
  }
}
