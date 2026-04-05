const STATUS_API = "/api/status";
const POLL_INTERVAL = 8000;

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
  if (!target) return;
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
    <article class="stat-card">
      <h3>Balances</h3>
      <div class="balance-card">${entries || "<p>No balances available.</p>"}</div>
      <p class="mode-row">Mode: <strong>${status?.mode ?? "unknown"}</strong></p>
    </article>
  `;
}

function renderStatusGrid(target, status) {
  if (!target) return;
  const training = status?.training || {};
  const assets = status?.balances || {};
  const assetCount = Object.values(assets).reduce(
    (acc, entry) => acc + (Object.keys(entry || {}).length || 0),
    0,
  );
  const enabledExchanges = status?.settings?.enabled_exchanges || [];
  const pairsCount = status?.available_pairs?.length ?? 0;
  const insightsCount = training?.insights?.length ?? 0;
  const lastCycle = training?.last_cycle
    ? new Date(training.last_cycle).toLocaleTimeString()
    : "not yet run";
  const errorNotice = training?.last_error ? `Last error: ${training.last_error}` : "Training running normally.";
  target.innerHTML = `
    <div class="stat-row">
      <article class="stat-card">
        <h3>Training state</h3>
        <p>Mode: <strong>${status?.mode ?? "unknown"}</strong></p>
        <p>State: <strong>${training?.state ?? "idle"}</strong>${training?.paused ? " (paused)" : ""}</p>
        <p>Last cycle: ${lastCycle}</p>
        <p class="stat-note">${errorNotice}</p>
      </article>
      <article class="stat-card">
        <h3>Coverage</h3>
        <p>Enabled exchanges: <strong>${enabledExchanges.length}</strong></p>
        <p>Markets tracked: <strong>${pairsCount}</strong></p>
        <p>Assets monitored: <strong>${assetCount}</strong></p>
        <p>Insights queued: <strong>${insightsCount}</strong></p>
      </article>
    </div>
  `;
}

function renderExchangeSummary(target, status) {
  if (!target) return;
  const exchanges = status?.settings?.enabled_exchanges || [];
  const availablePairs = status?.available_pairs?.length ?? 0;
  const insights = status?.training?.insights || [];
  target.innerHTML = `
    <article class="stat-card">
      <h3>Exchange Overview</h3>
      <p>Enabled exchanges: ${exchanges.length ? exchanges.join(", ") : "none"}</p>
      <p>Markets tracked: ${availablePairs}</p>
      <p>Recent algorithm insights stored: ${insights.length}</p>
    </article>
  `;
}

function renderPortfolioChart(target, status) {
  if (!target) return;
  const snapshots = status?.snapshots || [];
  const snapshotCount = snapshots.length;
  const summaryChips = snapshots
    .slice(0, 4)
    .map((snapshot) => `<span class="mini-chip">${snapshot.pair}</span>`)
    .join("");
  target.innerHTML = `
    <article class="stat-card">
      <h3>Portfolio snapshots</h3>
      <p>${snapshotCount} snapshots stored</p>
      <div class="snapshot-row">${summaryChips}</div>
      <p>Analytics records: ${status?.analytics?.length ?? 0}</p>
    </article>
  `;
}

function renderTrainingProgress(target, status) {
  if (!target) return;
  const training = status?.training || {};
  const insightList = training?.insights || [];
  const avgSlippage = Number(status?.analytics_summary?.avg_slippage) || 0;
  const fitScore = Math.min(100, Math.max(5, 100 - avgSlippage * 20));
  const insightScore = Math.min(100, insightList.length * 5);
  const insightText = insightList.length
    ? `${insightList.length} insights analyzed`
    : "Waiting for insights to accumulate";
  target.innerHTML = `
    <article class="stat-card">
      <h3>Training progress</h3>
      <p>Average slippage: <strong>${formatDecimal(avgSlippage)}</strong></p>
      <div class="progress-track">
        <span class="progress-fill" style="width:${fitScore}%"></span>
      </div>
      <p class="stat-note">Algorithm fit score: ${fitScore.toFixed(1)}% · ${insightText}</p>
      <div class="progress-track muted">
        <span class="progress-fill soft" style="width:${insightScore}%"></span>
      </div>
      <p class="stat-note">Insight bandwidth: ${insightScore.toFixed(1)}%</p>
    </article>
  `;
}

function renderAnalyticsSummary(target, status) {
  if (!target) return;
  const metrics = status?.analytics_summary || {};
  const entries = Object.entries(metrics);
  if (!entries.length) {
    target.innerHTML = `
      <article class="stat-card">
        <h3>Performance metrics</h3>
        <p>Collecting metrics from training cycles...</p>
      </article>
    `;
    return;
  }
  const rows = entries
    .map(([metric, value]) => {
      const numeric = Number(value) || 0;
      const width = Math.min(100, Math.max(10, numeric * 10));
      return `
        <li class="analytics-row">
          <div class="analytics-label">
            <span>${metric}</span>
            <strong>${numeric.toFixed(4)}</strong>
          </div>
          <div class="progress-track small">
            <span class="progress-fill" style="width:${width}%"></span>
          </div>
        </li>
      `;
    })
    .join("");
  target.innerHTML = `
    <article class="stat-card">
      <h3>Analytics summary</h3>
      <ul class="analytics-list">${rows}</ul>
    </article>
  `;
}

function renderPnLOverview(target, status) {
  if (!target) return;
  const trades = status?.recent_trades || [];
  let buyValue = 0;
  let sellValue = 0;
  trades.forEach((trade) => {
    const price = Number(trade.price) || 0;
    const quantity = Number(trade.quantity) || 0;
    if ((trade.side || "").toLowerCase().startsWith("sell")) {
      sellValue += price * quantity;
    } else {
      buyValue += price * quantity;
    }
  });
  const pnl = sellValue - buyValue;
  const total = buyValue + sellValue || 1;
  const sellWidth = Math.min(100, (sellValue / total) * 100);
  const buyWidth = Math.min(100, (buyValue / total) * 100);
  target.innerHTML = `
    <article class="stat-card">
      <h3>Estimated P&L</h3>
      <p>Sell value: <strong>${formatDecimal(sellValue)}</strong></p>
      <p>Buy value: <strong>${formatDecimal(buyValue)}</strong></p>
      <p>Estimated P&L: <strong>${formatDecimal(pnl)}</strong></p>
      <div class="pnl-bars">
        <div class="pnl-bar">
          <span>buys</span>
          <div class="progress-track small">
            <span class="progress-fill buy" style="width:${buyWidth}%"></span>
          </div>
        </div>
        <div class="pnl-bar">
          <span>sells</span>
          <div class="progress-track small">
            <span class="progress-fill sell" style="width:${sellWidth}%"></span>
          </div>
        </div>
      </div>
    </article>
  `;
}

function renderTradeHistory(target, status) {
  if (!target) return;
  const trades = status?.recent_trades || [];
  const rows = trades
    .slice(0, 10)
    .map(
      (trade) => {
        const pair = trade.pair || trade.cur || trade.market || "unknown";
        const side = (trade.side || trade.type || "unknown").toUpperCase();
        const price = trade.price ?? trade.rate ?? trade.avg_price ?? trade.trade_price ?? "--";
        const quantity = trade.quantity ?? trade.qty ?? "--";
        const timestamp = trade.timestamp || trade.created || trade.time || "";
        const formattedTime = timestamp ? new Date(timestamp).toLocaleString() : "";
        return `
          <tr>
            <td>${trade.exchange || "unknown"}</td>
            <td>${pair}</td>
            <td>${side}</td>
            <td>${formatDecimal(price)}</td>
            <td>${formatDecimal(quantity)}</td>
            <td>${formattedTime}</td>
          </tr>
        `;
      },
    )
    .join("");
  target.innerHTML = `
    <h3>Recent trades</h3>
    <div class="trade-table-wrapper">
      <table>
        <thead>
          <tr>
            <th>Exchange</th>
            <th>Pair</th>
            <th>Side</th>
            <th>Price</th>
            <th>Quantity</th>
            <th>When</th>
          </tr>
        </thead>
        <tbody>
          ${rows || '<tr><td colspan="6">No trades yet.</td></tr>'}
        </tbody>
      </table>
    </div>
  `;
}

function renderAlgorithmInsights(target, status) {
  if (!target) return;
  const insights = status?.training?.insights || [];
  const rows = insights
    .slice(-6)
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
    <h3>Algorithm insights</h3>
    <ul>${rows || "<li>Waiting for training cycles...</li>"}</ul>
  `;
}

function renderJobStatus(target, status) {
  if (!target) return;
  const jobs = status?.background_jobs ?? [];
  if (!jobs.length) {
    target.innerHTML = `<article class="stat-card"><h3>Background jobs</h3><p>Awaiting workload data.</p></article>`;
    return;
  }
  target.innerHTML = `
    <article class="stat-card">
      <h3>Background jobs</h3>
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
    </article>
  `;
}

function renderAuditLog(target, status) {
  if (!target) return;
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
    <h3>Audit log</h3>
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

let refreshTimer;

async function refreshDashboard() {
  const status = await fetchStatus();
  const summaryTarget = document.getElementById("balance-summary");
  const statusTarget = document.getElementById("status-grid");
  const exchangeTarget = document.getElementById("exchange-summary");
  const chartTarget = document.getElementById("portfolio-chart");
  const progressTarget = document.getElementById("training-progress");
  const analyticsTarget = document.getElementById("analytics-summary");
  const pnlTarget = document.getElementById("pnl-summary");
  const tradeTarget = document.getElementById("trade-history");
  const insightsTarget = document.getElementById("algorithm-insights");
  const jobTarget = document.getElementById("job-status");
  const auditTarget = document.getElementById("audit-log");
  renderBalanceSummary(summaryTarget, status);
  renderStatusGrid(statusTarget, status);
  renderExchangeSummary(exchangeTarget, status);
  renderPortfolioChart(chartTarget, status);
  renderTrainingProgress(progressTarget, status);
  renderAnalyticsSummary(analyticsTarget, status);
  renderPnLOverview(pnlTarget, status);
  renderTradeHistory(tradeTarget, status);
  renderAlgorithmInsights(insightsTarget, status);
  renderJobStatus(jobTarget, status);
  renderAuditLog(auditTarget, status);
  const statusEl = document.getElementById("api-status");
  if (statusEl) {
    statusEl.textContent = status ? `API Status: Connected` : "API Status: offline";
  }
}

export async function initializeDashboard() {
  const dashboard = document.getElementById("dashboard");
  if (!dashboard) return;
  dashboard.innerHTML = `
    <div class="panel-grid">
      <div id="balance-summary"></div>
      <div id="status-grid"></div>
    </div>
    <div class="panel-grid">
      <div id="exchange-summary"></div>
      <div id="pnl-summary"></div>
    </div>
    <div class="panel-grid">
      <div id="portfolio-chart"></div>
      <div id="training-progress"></div>
    </div>
    <div class="panel-grid">
      <div id="analytics-summary"></div>
      <div id="job-status"></div>
    </div>
    <div id="trade-history"></div>
    <div id="algorithm-insights"></div>
    <div id="audit-log" class="audit-log"></div>
  `;
  await refreshDashboard();
  refreshTimer = window.setInterval(refreshDashboard, POLL_INTERVAL);
}
