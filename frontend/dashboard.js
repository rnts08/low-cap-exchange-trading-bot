const STATUS_API = "/api/status";
const POLL_INTERVAL = 8000;
const SPARKLINE_WIDTH = 160;
const SPARKLINE_HEIGHT = 60;

function formatDecimal(value) {
  const numeric = Number(value);
  if (Number.isFinite(numeric)) {
    return numeric.toFixed(8);
  }
  return value ?? "--";
}

function buildSparkline(values, width = SPARKLINE_WIDTH, height = SPARKLINE_HEIGHT) {
  if (!values || values.length < 2) {
    return "";
  }
  const clean = values.filter((num) => Number.isFinite(num));
  if (clean.length < 2) {
    return "";
  }
  const min = Math.min(...clean);
  const max = Math.max(...clean);
  const range = Math.max(max - min, 1e-6);
  const step = width / Math.max(clean.length - 1, 1);
  const points = clean
    .map((value, idx) => {
      const x = idx * step;
      const y = height - ((value - min) / range) * height;
      return `${x},${y}`;
    })
    .join(" ");
  return `
    <svg
      class="sparkline"
      viewBox="0 0 ${width} ${height}"
      preserveAspectRatio="none"
      role="img"
      aria-label="sparkline"
    >
      <polyline points="${points}" />
    </svg>
  `;
}

function flattenPairMetadata(pairs) {
  if (!pairs) {
    return [];
  }
  if (Array.isArray(pairs)) {
    return pairs;
  }
  if (typeof pairs === "object") {
    return Object.values(pairs).flat();
  }
  return [];
}

function summarizePairs(pairs) {
  const flat = flattenPairMetadata(pairs);
  if (!flat.length) {
    return "none";
  }
  const preview = flat.slice(0, 4).join(", ");
  const more = flat.length > 4 ? ` +${flat.length - 4} more` : "";
  return `${flat.length} tracked (${preview}${more})`;
}

function normalizeSupportedExchanges(raw = []) {
  return (raw || []).map((entry) => {
    if (typeof entry === "string") {
      return { id: entry, label: entry };
    }
    const id = entry?.id || entry?.value || entry;
    const label = entry?.label || entry?.name || id;
    return { id, label };
  });
}

function getExchangeLabel(status, exchangeId) {
  const supported = normalizeSupportedExchanges(status?.settings?.supported_exchanges || []);
  const descriptor = supported.find((entry) => entry.id === exchangeId);
  return descriptor?.label || exchangeId;
}

function summarizeInsight(result) {
  if (!result) {
    return "<em>waiting for insight</em>";
  }
  const parts = Object.entries(result)
    .slice(0, 3)
    .map(([key, value]) => {
      if (Array.isArray(value)) {
        return `${key}: ${value.length} items`;
      }
      if (typeof value === "object" && value) {
        return `${key}: ${Object.keys(value).join(",")}`;
      }
      const numeric = Number.isFinite(Number(value)) ? Number(value).toFixed(4) : value;
      return `${key}: ${numeric}`;
    });
  return parts.join(" · ");
}

async function handleDashboardTrainingToggle(paused) {
  const action = paused ? "resume" : "pause";
  try {
    const resp = await fetch("/api/training", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action }),
    });
    const data = await resp.json();
    if (!resp.ok || !data.success) {
      throw new Error(data.error ?? data.message ?? "training toggle failed");
    }
    await refreshDashboard();
  } catch (error) {
    console.error("Dashboard training toggle failed", error);
  }
}

function renderModeControl(target, status) {
  if (!target) return;
  const mode = status?.mode ?? "training";
  const training = status?.training || {};
  const state = training?.state ?? "idle";
  const paused = Boolean(training?.paused);
  const disabled = state === "waiting_credentials" ? "disabled" : "";
  target.innerHTML = `
    <article class="stat-card mode-card">
      <h3>Mode control</h3>
      <p>Mode: <strong>${mode}</strong></p>
      <p>Training loop: <strong>${state}</strong>${paused ? " (paused)" : ""}</p>
      <p class="stat-note">${training?.last_error ? `Last error: ${training.last_error}` : "Training running normally."}</p>
      <div class="mode-row">
        <button id="dashboard-training-toggle" ${disabled}>
          ${paused ? "Resume training" : "Pause training"}
        </button>
      </div>
    </article>
  `;
  target.querySelector("#dashboard-training-toggle")?.addEventListener("click", () =>
    handleDashboardTrainingToggle(paused),
  );
}

function renderPerformanceCharts(target, status) {
  if (!target) return;
  const snapshots = status?.snapshots || [];
  const midSeries = snapshots
    .map((snapshot) => {
      const book = snapshot.data || {};
      const bids = book.bids || [];
      const asks = book.asks || [];
      if (!bids.length || !asks.length) {
        return null;
      }
      const mid = (Number(bids[0].price) + Number(asks[0].price)) / 2;
      return Number.isFinite(mid) ? mid : null;
    })
    .filter((value) => Number.isFinite(value));
  const analytics = status?.analytics || [];
  const slippageSeries = analytics
    .filter((entry) => entry.metric === "avg_slippage")
    .map((entry) => Number(entry.value));
  const midChart = buildSparkline(midSeries);
  const slipChart = buildSparkline(slippageSeries);
  target.innerHTML = `
    <article class="stat-card chart-card">
      <h3>Mid-price trend</h3>
      ${midChart || "<p>No snapshots yet.</p>"}
    </article>
    <article class="stat-card chart-card">
      <h3>Slippage history</h3>
      ${slipChart || "<p>No slippage metrics yet.</p>"}
    </article>
  `;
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

function renderExchangeCoverage(target, status) {
  if (!target) return;
  const summary = status?.training?.exchange_summary || {};
  const enabled = status?.settings?.enabled_exchanges || [];
  const tracked = Object.keys(summary);
  const exchanges = Array.from(new Set([...enabled, ...tracked]));
  if (!exchanges.length) {
    target.innerHTML = `
      <article class="stat-card">
        <h3>Exchange coverage</h3>
        <p>No exchanges configured yet. Enable providers in settings to track more markets.</p>
      </article>
    `;
    return;
  }
  const rows = exchanges
    .map((exchange) => {
      const data = summary[exchange] || {};
      const pairCount = data.pairs_tracked || 0;
      const trades = data.trades_collected || 0;
      const width = Math.min(100, Math.max(8, pairCount * 8 + trades * 2));
      return `
        <div class="analytics-row">
          <div class="analytics-label">
            <span>${getExchangeLabel(status, exchange)}</span>
            <strong>${pairCount} pairs · ${trades} trades</strong>
          </div>
          <div class="progress-track small">
            <span class="progress-fill" style="width:${width}%"></span>
          </div>
        </div>
      `;
    })
    .join("");
  target.innerHTML = `
    <article class="stat-card">
      <h3>Exchange coverage</h3>
      ${rows}
      <p class="stat-note">${exchanges.length} exchanges monitored (${status?.available_pairs?.length ?? 0} markets available)</p>
    </article>
  `;
}

function renderPairInsights(target, status) {
  if (!target) return;
  const summary = status?.training?.pair_summary || {};
  const summaryEntries = Object.entries(summary)
    .sort(([, first], [, second]) => (second.score || 0) - (first.score || 0))
    .slice(0, 6);
  if (!summaryEntries.length) {
    target.innerHTML = `
      <article class="stat-card">
        <h3>Pair insights</h3>
        <p>Waiting for insights to arrive across your selected markets.</p>
      </article>
    `;
    return;
  }
  const rows = summaryEntries
    .map(
      ([pair, info]) => `
        <li>
          <strong>${pair}</strong>
          <span class="audit-detail-row">
            ${getExchangeLabel(status, info.exchange)} · ${info.algorithm} · Score ${formatDecimal(info.score)}
          </span>
          ${summarizeInsight(info.result)}
        </li>
      `,
    )
    .join("");
  target.innerHTML = `
    <article class="stat-card">
      <h3>Pair insights</h3>
      <ul class="analytics-list">${rows}</ul>
    </article>
  `;
}

function renderInsightTimeline(target, status) {
  if (!target) return;
  const history = status?.training?.insight_history || [];
  const values = history.map((entry) => Number(entry?.result?.score) || 0);
  const sparkline = buildSparkline(values);
  const latest = history[history.length - 1];
  const detail = latest
    ? `${latest.pair} · ${latest.algorithm} · ${formatDecimal(latest.result?.score)}`
    : "No insights yet.";
  target.innerHTML = `
    <article class="stat-card chart-card">
      <h3>Insight timeline</h3>
      ${sparkline || "<p>No insight data yet.</p>"}
      <p class="stat-note">${detail}</p>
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

function renderTrainingOutcome(target, status) {
  if (!target) return;
  const training = status?.training || {};
  const pairs = training?.pairs || {};
  const pairCount = Object.values(pairs || {}).reduce(
    (acc, entry) => acc + ((entry || []).length || 0),
    0,
  );
  const insights = training?.insights?.length || 0;
  const lastCycle = training?.last_cycle
    ? new Date(training.last_cycle).toLocaleTimeString()
    : "not yet executed";
  const errorNote = training?.last_error ? `Last error: ${training.last_error}` : "Training is tracking markets normally.";
  target.innerHTML = `
    <article class="stat-card">
      <h3>Training outcome</h3>
      <p>Tracked pairs: <strong>${pairCount}</strong></p>
      <p>Insights generated: <strong>${insights}</strong></p>
      <p>Last cycle: <strong>${lastCycle}</strong></p>
      <p class="stat-note">${errorNote}</p>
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

function renderAlgorithmScores(target, status) {
  if (!target) return;
  const scoreboard = status?.training?.algorithm_scores || {};
  const entries = Object.entries(scoreboard)
    .sort(([, first], [, second]) => (second.score || 0) - (first.score || 0))
    .slice(0, 5)
    .map(
      ([pair, info]) => `
        <li>
          <strong>${pair}</strong>
          <span class="audit-detail-row">
            ${info.algorithm} · ${formatDecimal(info.score)}
          </span>
        </li>
      `,
    )
    .join("");
  target.innerHTML = `
    <article class="stat-card">
      <h3>Algorithm scoreboard</h3>
      <ul class="analytics-list">${entries || "<li>No algorithm scores yet.</li>"}</ul>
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
          <span class="audit-detail-row">${summarizeInsight(insight.result)}</span>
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
                <p>Pairs: ${summarizePairs(job.metadata.pairs)}</p>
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
  const tradesTarget = document.getElementById("trade-history");
  const performanceTarget = document.getElementById("performance-charts");
  const trainingProgressTarget = document.getElementById("training-progress");
  const trainingOutcomeTarget = document.getElementById("training-outcome");
  const analyticsTarget = document.getElementById("analytics-summary");
  const exchangeCoverageTarget = document.getElementById("exchange-coverage");
  const pairInsightsTarget = document.getElementById("pair-insights");
  const modeTarget = document.getElementById("mode-control");
  const statusTarget = document.getElementById("status-grid");
  const exchangeTarget = document.getElementById("exchange-summary");
  const pnlTarget = document.getElementById("pnl-summary");
  const portfolioTarget = document.getElementById("portfolio-chart");
  const scoreTarget = document.getElementById("algorithm-scores");
  const timelineTarget = document.getElementById("insight-timeline");
  const jobTarget = document.getElementById("job-status");
  const insightsTarget = document.getElementById("algorithm-insights");
  const auditTarget = document.getElementById("audit-log");
  renderBalanceSummary(summaryTarget, status);
  renderTradeHistory(tradesTarget, status);
  renderPerformanceCharts(performanceTarget, status);
  renderTrainingProgress(trainingProgressTarget, status);
  renderTrainingOutcome(trainingOutcomeTarget, status);
  renderAnalyticsSummary(analyticsTarget, status);
  renderExchangeCoverage(exchangeCoverageTarget, status);
  renderPairInsights(pairInsightsTarget, status);
  renderModeControl(modeTarget, status);
  renderStatusGrid(statusTarget, status);
  renderExchangeSummary(exchangeTarget, status);
  renderPnLOverview(pnlTarget, status);
  renderPortfolioChart(portfolioTarget, status);
  renderAlgorithmScores(scoreTarget, status);
  renderInsightTimeline(timelineTarget, status);
  renderJobStatus(jobTarget, status);
  renderAlgorithmInsights(insightsTarget, status);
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
      <div class="middle-column">
        <div id="trade-history"></div>
        <div id="performance-charts"></div>
      </div>
    </div>
    <div class="panel-grid">
      <div id="training-progress"></div>
      <div id="training-outcome"></div>
    </div>
    <div class="panel-grid">
      <div id="analytics-summary"></div>
      <div id="exchange-coverage"></div>
    </div>
    <div class="panel-grid">
      <div id="pair-insights"></div>
      <div id="mode-control"></div>
    </div>
    <div class="panel-grid">
      <div id="status-grid"></div>
      <div id="exchange-summary"></div>
    </div>
    <div class="panel-grid">
      <div id="pnl-summary"></div>
      <div id="portfolio-chart"></div>
    </div>
    <div class="panel-grid">
      <div id="algorithm-scores"></div>
      <div id="insight-timeline"></div>
    </div>
    <div class="panel-grid">
      <div id="job-status"></div>
      <div id="algorithm-insights"></div>
    </div>
    <div class="panel-grid full-width-row">
      <div id="audit-log" class="audit-log full-width-card"></div>
    </div>
  `;
  await refreshDashboard();
  refreshTimer = window.setInterval(refreshDashboard, POLL_INTERVAL);
}
