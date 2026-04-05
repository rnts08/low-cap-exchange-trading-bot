const STATUS_API = "/api/status";

function formatDecimal(value) {
  const numeric = Number(value);
  if (Number.isFinite(numeric)) {
    return numeric.toFixed(8);
  }
  return value ?? "--";
}

async function fetchStatus() {
  try {
    const resp = await fetch(STATUS_API);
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
  const balances = status?.balances || {};
  const entries = Object.entries(balances)
    .map(([exchange, assets]) => {
      const assetRow = Object.entries(assets || {})
        .map(
          ([asset, amount]) =>
            `<span class="asset-pill">${asset}: ${formatDecimal(amount)}</span>`,
        )
        .join("");
      return `
        <div class="balance-exchange">
          <strong>${exchange}</strong>
          <div class="asset-row">${assetRow || "<em>no assets</em>"}</div>
        </div>
      `;
    })
    .join("");
  target.innerHTML = `
    <div class="balance-card">
      <h2>Balances</h2>
      ${entries || "<p>No balances available.</p>"}
      <p class="mode-row">Mode: <strong>${status?.mode ?? "unknown"}</strong></p>
    </div>
  `;
}

function renderExchangeSummary(target, status) {
  const exchanges = status?.settings?.enabled_exchanges || [];
  const availablePairs = status?.available_pairs?.length ?? 0;
  const insights = status?.training?.insights || [];
  target.innerHTML = `
    <h3>Exchange Overview</h3>
    <p>Enabled exchanges: ${exchanges.length ? exchanges.join(", ") : "none"}</p>
    <p>Available markets tracked: ${availablePairs}</p>
    <p>Recent algorithm insights: ${insights.length}</p>
  `;
}

function renderCharts(target, status) {
  const snapshotCount = status?.snapshots?.length ?? 0;
  target.innerHTML = `
    <h3>Portfolio Snapshots</h3>
    <p>${snapshotCount} snapshots stored</p>
    <div class="chart">Corrections: ${snapshotCount ? "active" : "warming up"}</div>
  `;
}

function renderTrainingProgress(target, status) {
  const avgSlippage = Number(status?.analytics_summary?.avg_slippage) || 0;
  const progress = Math.min(100, avgSlippage * 10);
  target.innerHTML = `
    <h3>Training Progress</h3>
    <progress value="${progress}" max="100"></progress>
    <p>Average slippage: ${avgSlippage ? formatDecimal(avgSlippage) : "n/a"}</p>
  `;
}

function renderTradeHistory(target, status) {
  const trades = status?.recent_trades || [];
  const rows = trades
    .slice(0, 8)
    .map(
      (trade) => `
        <li>
          <strong>${trade.exchange || "unknown"}</strong> ${trade.order_type || trade.side || "trade"}
          ${trade.cur || trade.pair || trade.market || ""}
          @ ${formatDecimal(trade.price || trade.rate)} (${new Date(
            trade.trade_at || trade.timestamp || "",
          ).toLocaleTimeString()})
        </li>
      `,
    )
    .join("");
  target.innerHTML = `
    <h3>Recent Trades</h3>
    <ul>${rows || "<li>No trades captured yet.</li>"}</ul>
  `;
}

function renderAlgorithmInsights(target, status) {
  const insights = status?.training?.insights || [];
  const rows = insights
    .slice(-5)
    .reverse()
    .map(
      (insight) => `
        <li>
          <strong>${insight.algorithm}</strong> (${insight.exchange} - ${insight.pair})
          <span class="audit-detail-row">${JSON.stringify(insight.result)}</span>
        </li>
      `,
    )
    .join("");
  target.innerHTML = `
    <h3>Algorithm Insights</h3>
    <ul>${rows || "<li>Waiting for training cycles...</li>"}</ul>
  `;
}

function renderJobStatus(target, status) {
  const jobs = status?.background_jobs ?? [];
  if (!jobs.length) {
    target.innerHTML = `<h3>Background Jobs</h3><p>Awaiting workload data.</p>`;
    return;
  }
  target.innerHTML = `
    <h3>Background Jobs</h3>
    <ul>
      ${jobs
        .map(
          (job) => `
            <li>
              <strong>${job.mode}</strong> (started ${new Date(job.started).toLocaleString()})
              <p>Status: ${job.metadata.status || "idle"}</p>
              <p>Pairs: ${job.metadata.pairs ? job.metadata.pairs.join(", ") : "---"}</p>
            </li>
          `,
        )
        .join("")}
    </ul>
  `;
}

function renderAuditLog(target, status) {
  const actions = status?.recent_actions ?? [];
  const items = actions
    .map(
      (action) =>
        `<li>
          ${new Date(action.timestamp).toLocaleString()} – <strong>${action.action}</strong>
          ${formatAuditDetail(action.detail)}
        </li>`,
    )
    .join("");
  target.innerHTML = `
    <h3>Audit Log</h3>
    <ul>${items || "<li>No actions recorded yet.</li>"}</ul>
  `;
}

function formatAuditDetail(detail) {
  if (!detail) {
    return "";
  }
  const entries = Object.entries(detail)
    .map(([key, value]) => {
      const normalized = key.toLowerCase();
      if (normalized.includes("key") || normalized.includes("secret")) {
        return `<span class="audit-detail">${key}: configured</span>`;
      }
      if (Array.isArray(value)) {
        return `<span class="audit-detail">${key}: ${value.length} items</span>`;
      }
      if (typeof value === "object" && value) {
        return `<span class="audit-detail">${key}: {${Object.keys(value).join(",")}}</span>`;
      }
      return `<span class="audit-detail">${key}: ${value}</span>`;
    })
    .filter(Boolean);
  return entries.length ? `<div class="audit-detail-row">${entries.join(" · ")}</div>` : "";
}

export async function initializeDashboard() {
  const dashboard = document.getElementById("dashboard");
  if (!dashboard) return;
  dashboard.innerHTML = `
    <div id="balance-summary"></div>
    <div id="exchange-summary"></div>
    <div id="portfolio-chart"></div>
    <div id="training-progress"></div>
    <div id="trade-history"></div>
    <div id="algorithm-insights"></div>
    <div id="audit-log" class="audit-log"></div>
  `;
  const status = await fetchStatus();
  const summaryTarget = document.getElementById("balance-summary");
  const exchangeTarget = document.getElementById("exchange-summary");
  const chartTarget = document.getElementById("portfolio-chart");
  const progressTarget = document.getElementById("training-progress");
  const tradeTarget = document.getElementById("trade-history");
  const insightsTarget = document.getElementById("algorithm-insights");
  const auditTarget = document.getElementById("audit-log");
  renderBalanceSummary(summaryTarget, status);
  renderExchangeSummary(exchangeTarget, status);
  renderCharts(chartTarget, status);
  renderTrainingProgress(progressTarget, status);
  renderTradeHistory(tradeTarget, status);
  renderAlgorithmInsights(insightsTarget, status);
  renderAuditLog(auditTarget, status);

  const statusEl = document.getElementById("api-status");
  if (statusEl) {
    statusEl.textContent = status ? "API Status: Connected" : "API Status: offline";
  }
}
