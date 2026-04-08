import { formatDecimal, buildSparkline } from "./utils.js";
import { subscribeStatus, refreshStatus, startStatusStream } from "./status_stream.js";

const HISTORY_LIMIT = 120;
const DASHBOARD_HISTORY = {
  midByPair: new Map(),
  slippageSeries: [],
  cycleSuccessSeries: [],
  balanceHistory: [],
  seenSnapshots: new Set(),
  seenAnalytics: new Set(),
  seenCycles: new Set(),
};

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

function appendBounded(series, value, limit = HISTORY_LIMIT) {
  series.push(value);
  if (series.length > limit) {
    series.splice(0, series.length - limit);
  }
}

function recordStatusHistory(status) {
  if (!status) return;
  const snapshots = status?.snapshots || [];
  snapshots.forEach((snapshot) => {
    const pair = snapshot?.pair;
    const key = `${pair}:${snapshot?.timestamp}`;
    if (!pair || DASHBOARD_HISTORY.seenSnapshots.has(key)) {
      return;
    }
    DASHBOARD_HISTORY.seenSnapshots.add(key);
    if (DASHBOARD_HISTORY.seenSnapshots.size > 600) {
      DASHBOARD_HISTORY.seenSnapshots.clear();
    }
    const book = snapshot?.data || {};
    const bids = Array.isArray(book?.bids) ? book.bids : [];
    const asks = Array.isArray(book?.asks) ? book.asks : [];
    if (!bids.length || !asks.length) {
      return;
    }
    const bestBid = Number(bids[0]?.price);
    const bestAsk = Number(asks[0]?.price);
    if (!Number.isFinite(bestBid) || !Number.isFinite(bestAsk)) {
      return;
    }
    const mid = (bestBid + bestAsk) / 2;
    const series = DASHBOARD_HISTORY.midByPair.get(pair) || [];
    appendBounded(series, mid);
    DASHBOARD_HISTORY.midByPair.set(pair, series);
  });
  const analytics = status?.analytics || [];
  analytics.forEach((entry) => {
    if (entry?.metric !== "avg_slippage") {
      return;
    }
    const key = `${entry?.pair}:${entry?.metric}:${entry?.recorded}`;
    if (DASHBOARD_HISTORY.seenAnalytics.has(key)) {
      return;
    }
    DASHBOARD_HISTORY.seenAnalytics.add(key);
    if (DASHBOARD_HISTORY.seenAnalytics.size > 600) {
      DASHBOARD_HISTORY.seenAnalytics.clear();
    }
    const value = Number(entry?.value);
    if (Number.isFinite(value)) {
      appendBounded(DASHBOARD_HISTORY.slippageSeries, value);
    }
  });
  const cycle = status?.training?.cycle_summary || {};
  if (cycle?.timestamp) {
    const key = String(cycle.timestamp);
    if (!DASHBOARD_HISTORY.seenCycles.has(key)) {
      DASHBOARD_HISTORY.seenCycles.add(key);
      if (DASHBOARD_HISTORY.seenCycles.size > 300) {
        DASHBOARD_HISTORY.seenCycles.clear();
      }
      const total = Number(cycle.total_pairs) || 0;
      const processed = Number(cycle.processed_pairs) || 0;
      const successRate = total > 0 ? (processed / total) * 100 : 0;
      appendBounded(DASHBOARD_HISTORY.cycleSuccessSeries, successRate);
    }
  }
  recordBalanceHistory(status);
}

function recordBalanceHistory(status) {
  const balances = status?.balances || {};
  let totalBalance = 0;
  Object.values(balances).forEach((assets) => {
    Object.values(assets || {}).forEach((data) => {
      let amount = 0;
      if (typeof data === "number") {
        amount = Number(data);
      } else if (typeof data === "object" && data !== null) {
        amount = Number(data.available || data.balance || 0) + Number(data.locked || data.hold || 0);
      }
      totalBalance += amount;
    });
  });
  if (totalBalance > 0) {
    appendBounded(DASHBOARD_HISTORY.balanceHistory, totalBalance);
  }
}

function renderBalanceHistoryChart(target, status) {
  if (!target) return;
  const history = DASHBOARD_HISTORY.balanceHistory || [];
  const chart = buildSparkline(history);
  const current = history.length > 0 ? history[history.length - 1] : 0;
  const start = history.length > 0 ? history[0] : 0;
  const change = start > 0 ? ((current - start) / start) * 100 : 0;
  target.innerHTML = `
    <article class="stat-card chart-card">
      <h3>Balance history</h3>
      <p>Current: <strong>${formatDecimal(current)}</strong></p>
      <p class="stat-note">Change: ${change >= 0 ? "+" : ""}${change.toFixed(2)}%</p>
      ${chart || "<p>No balance history yet.</p>"}
    </article>
  `;
}

function selectPrimaryPair(status) {
  const summary = status?.training?.pair_summary || {};
  const ranked = Object.entries(summary).sort(([, a], [, b]) => (b?.score || 0) - (a?.score || 0));
  if (ranked.length) {
    return ranked[0][0];
  }
  const keys = Array.from(DASHBOARD_HISTORY.midByPair.keys());
  return keys[0] || null;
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
    await refreshStatus();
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

function renderCycleHealth(target, status) {
  if (!target) return;
  const summary = status?.training?.cycle_summary || {};
  const totalPairs = Number(summary.total_pairs) || 0;
  const processedPairs = Number(summary.processed_pairs) || 0;
  const failedPairs = Number(summary.failed_pairs) || 0;
  const successRate = totalPairs > 0 ? (processedPairs / totalPairs) * 100 : 0;
  const exchanges = summary.exchanges || {};
  const exchangeRows = Object.entries(exchanges)
    .map(([exchange, details]) => {
      const failed = Number(details?.failed) || 0;
      const processed = Number(details?.processed) || 0;
      const pairs = Number(details?.pairs) || 0;
      const width = pairs > 0 ? Math.min(100, Math.max(8, (processed / pairs) * 100)) : 0;
      return `
        <li class="analytics-row">
          <div class="analytics-label">
            <span>${getExchangeLabel(status, exchange)}</span>
            <strong>${processed}/${pairs}${failed ? ` · ${failed} failed` : ""}</strong>
          </div>
          <div class="progress-track small">
            <span class="progress-fill" style="width:${width}%"></span>
          </div>
        </li>
      `;
    })
    .join("");
  const stamp = summary.timestamp ? new Date(summary.timestamp * 1000).toLocaleTimeString() : "not yet run";
  target.innerHTML = `
    <article class="stat-card">
      <h3>Cycle health</h3>
      <p>Processed pairs: <strong>${processedPairs}/${totalPairs || 0}</strong></p>
      <p>Failed pairs: <strong>${failedPairs}</strong></p>
      <div class="progress-track">
        <span class="progress-fill ${failedPairs ? "sell" : ""}" style="width:${Math.max(successRate, totalPairs ? 5 : 0)}%"></span>
      </div>
      <p class="stat-note">Success rate: ${successRate.toFixed(1)}% · Last cycle ${stamp}</p>
      <ul class="analytics-list">${exchangeRows || "<li>No exchange cycle data yet.</li>"}</ul>
    </article>
  `;
}

function renderFailureSummary(target, status) {
  if (!target) return;
  const actions = status?.recent_actions || [];
  const failures = actions
    .filter((entry) => entry.action === "training_pair_error" || entry.action === "training_cycle_error")
    .slice(0, 8);
  if (!failures.length) {
    target.innerHTML = `
      <article class="stat-card">
        <h3>Failure summary</h3>
        <p>No recent training failures.</p>
      </article>
    `;
    return;
  }
  const rows = failures
    .map((entry) => {
      const detail = entry.detail || {};
      const exchange = detail.exchange ? getExchangeLabel(status, detail.exchange) : "global";
      const pair = detail.pair || "-";
      const reason = detail.error || "unknown";
      return `
        <li>
          <strong>${entry.action}</strong>
          <span class="audit-detail-row">${new Date(entry.timestamp).toLocaleTimeString()} · ${exchange} · ${pair}</span>
          <span class="audit-detail-row">Reason: ${reason}</span>
        </li>
      `;
    })
    .join("");
  target.innerHTML = `
    <article class="stat-card">
      <h3>Failure summary</h3>
      <ul class="analytics-list">${rows}</ul>
    </article>
  `;
}

function renderPairMetricTrends(target, status) {
  if (!target) return;
  const primaryPair = selectPrimaryPair(status);
  const midSeries = primaryPair ? DASHBOARD_HISTORY.midByPair.get(primaryPair) || [] : [];
  const slippageSeries = DASHBOARD_HISTORY.slippageSeries || [];
  const midChart = buildSparkline(midSeries);
  const slipChart = buildSparkline(slippageSeries);
  target.innerHTML = `
    <article class="stat-card chart-card">
      <h3>Pair trends</h3>
      <p>Primary pair: <strong>${primaryPair || "n/a"}</strong></p>
      <p class="stat-note">Mid-price over stream updates (${midSeries.length} points)</p>
      ${midChart || "<p>No mid-price data yet.</p>"}
      <p class="stat-note">Avg slippage over stream updates (${slippageSeries.length} points)</p>
      ${slipChart || "<p>No slippage data yet.</p>"}
    </article>
  `;
}

function renderCycleTimeline(target) {
  if (!target) return;
  const series = DASHBOARD_HISTORY.cycleSuccessSeries || [];
  const chart = buildSparkline(series);
  const latest = series.length ? series[series.length - 1] : null;
  target.innerHTML = `
    <article class="stat-card chart-card">
      <h3>Cycle timeline</h3>
      <p class="stat-note">Training cycle success rate history (${series.length} cycles)</p>
      ${chart || "<p>No cycle history yet.</p>"}
      <p class="stat-note">${latest == null ? "Waiting for cycle summaries." : `Latest success rate: ${latest.toFixed(1)}%`}</p>
    </article>
  `;
}

function renderGhostAlignment(target, status) {
  if (!target) return;
  const training = status?.training || {};
  const alignment = training?.ghost_alignment || {};
  const rows = (training?.ghost_trades || [])
    .slice(-5)
    .reverse()
    .map(
      (entry) => `
        <li>
          <strong>${entry.pair}</strong>
          <span class="audit-detail-row">
            ${entry.best_algorithm?.algorithm || "n/a"} · ${(entry.best_algorithm?.side || "hold").toUpperCase()} vs ${(entry.actual_trade?.side || "n/a").toUpperCase()}
          </span>
          <span class="audit-detail-row">Alignment: ${entry.alignment || "unknown"} · Slippage: ${formatDecimal(entry.ghost_slippage)}</span>
        </li>
      `,
    )
    .join("");
  target.innerHTML = `
    <article class="stat-card">
      <h3>Ghost alignment</h3>
      <p>Match: <strong>${alignment.matches || 0}</strong> · Mismatch: <strong>${alignment.mismatches || 0}</strong> · Unknown: <strong>${alignment.unknown || 0}</strong></p>
      <ul class="analytics-list">${rows || "<li>No ghost/market comparisons yet.</li>"}</ul>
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

function renderAlgorithmFitChart(target, status) {
  if (!target) return;
  const insights = status?.training?.insight_history || [];
  const scoresByAlgo = {};
  insights.forEach((entry) => {
    const algo = entry.algorithm || "unknown";
    const score = Number(entry.result?.score) || 0;
    if (!scoresByAlgo[algo]) {
      scoresByAlgo[algo] = [];
    }
    scoresByAlgo[algo].push(score);
  });
  const algoEntries = Object.entries(scoresByAlgo)
    .map(([algo, scores]) => ({
      algo,
      avg: scores.reduce((a, b) => a + b, 0) / scores.length,
      latest: scores[scores.length - 1],
    }))
    .sort((a, b) => b.avg - a.avg)
    .slice(0, 5);
  const chartData = algoEntries.map((e) => e.latest);
  const chart = buildSparkline(chartData);
  const rows = algoEntries
    .map((e) => `<li><strong>${e.algo}</strong>: avg ${e.avg.toFixed(4)} · latest ${e.latest.toFixed(4)}</li>`)
    .join("");
  target.innerHTML = `
    <article class="stat-card chart-card">
      <h3>Algorithm fit</h3>
      ${chart || "<p>Collecting data...</p>"}
      <ul class="analytics-list compact">${rows || "<li>No algorithm data yet.</li>"}</ul>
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

export function refreshDashboard(status) {
  if (!status) {
    return;
  }
  recordStatusHistory(status);

  const modeEl = document.getElementById("stat-mode");
  const stateEl = document.getElementById("stat-state");
  const pairsEl = document.getElementById("stat-pairs");
  const balanceEl = document.getElementById("stat-balance");
  
  if (modeEl) modeEl.textContent = status?.mode ?? "-";
  if (stateEl) {
    const training = status?.training || {};
    const state = training?.state ?? "idle";
    const paused = training?.paused ? " (paused)" : "";
    stateEl.textContent = state + paused;
  }
  if (pairsEl) pairsEl.textContent = status?.available_pairs?.length ?? 0;
  if (balanceEl) {
    const balances = status?.balances || {};
    let total = 0;
    Object.values(balances).forEach((assets) => {
      Object.values(assets || {}).forEach((data) => {
        let amount = 0;
        if (typeof data === "number") amount = Number(data);
        else if (typeof data === "object" && data !== null) amount = Number(data.available || data.balance || 0) + Number(data.locked || data.hold || 0);
        total += amount;
      });
    });
    balanceEl.textContent = "$" + total.toFixed(2);
  }

  const trainingProgressTarget = document.getElementById("training-progress");
  const trainingOutcomeTarget = document.getElementById("training-outcome");
  const analyticsTarget = document.getElementById("analytics-summary");
  const exchangeCoverageTarget = document.getElementById("exchange-coverage");
  const cycleHealthTarget = document.getElementById("cycle-health");
  const failureSummaryTarget = document.getElementById("failure-summary");
  const ghostAlignmentTarget = document.getElementById("ghost-alignment");
  const pairTrendTarget = document.getElementById("pair-trends");
  const cycleTimelineTarget = document.getElementById("cycle-timeline");
  const pairInsightsTarget = document.getElementById("pair-insights");
  const modeTarget = document.getElementById("mode-control");
  const statusTarget = document.getElementById("status-grid");
  const exchangeTarget = document.getElementById("exchange-summary");
  const pnlTarget = document.getElementById("pnl-summary");
  const portfolioTarget = document.getElementById("portfolio-chart");
  const scoreTarget = document.getElementById("algorithm-scores");
  const fitTarget = document.getElementById("algorithm-fit");
  const timelineTarget = document.getElementById("insight-timeline");
  const jobTarget = document.getElementById("job-status");
  const insightsTarget = document.getElementById("algorithm-insights");
  const auditTarget = document.getElementById("audit-log");
  const balanceHistoryTarget = document.getElementById("balance-history");
  renderTrainingProgress(trainingProgressTarget, status);
  renderTrainingOutcome(trainingOutcomeTarget, status);
  renderAnalyticsSummary(analyticsTarget, status);
  renderCycleHealth(cycleHealthTarget, status);
  renderFailureSummary(failureSummaryTarget, status);
  renderGhostAlignment(ghostAlignmentTarget, status);
  renderPairMetricTrends(pairTrendTarget, status);
  renderCycleTimeline(cycleTimelineTarget, status);
  renderExchangeCoverage(exchangeCoverageTarget, status);
  renderPairInsights(pairInsightsTarget, status);
  renderModeControl(modeTarget, status);
  renderStatusGrid(statusTarget, status);
  renderExchangeSummary(exchangeTarget, status);
  renderAlgorithmFitChart(fitTarget, status);
  renderAlgorithmScores(scoreTarget, status);
  renderPnLOverview(pnlTarget, status);
  renderBalanceHistoryChart(balanceHistoryTarget, status);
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
    <!-- Quick Stats Row -->
    <div class="row g-3 mb-4">
      <div class="col-6 col-lg-3">
        <div class="card-custom card h-100">
          <div class="card-body text-center">
            <div class="stat-icon text-primary mb-2"><i class="fas fa-robot fa-2x"></i></div>
            <div class="stat-value" id="stat-mode">-</div>
            <div class="stat-label">Mode</div>
          </div>
        </div>
      </div>
      <div class="col-6 col-lg-3">
        <div class="card-custom card h-100">
          <div class="card-body text-center">
            <div class="stat-icon text-success mb-2"><i class="fas fa-circle fa-2x"></i></div>
            <div class="stat-value" id="stat-state">-</div>
            <div class="stat-label">Training State</div>
          </div>
        </div>
      </div>
      <div class="col-6 col-lg-3">
        <div class="card-custom card h-100">
          <div class="card-body text-center">
            <div class="stat-icon text-warning mb-2"><i class="fas fa-chart-line fa-2x"></i></div>
            <div class="stat-value" id="stat-pairs">0</div>
            <div class="stat-label">Markets Tracked</div>
          </div>
        </div>
      </div>
      <div class="col-6 col-lg-3">
        <div class="card-custom card h-100">
          <div class="card-body text-center">
            <div class="stat-icon text-info mb-2"><i class="fas fa-money-bill-wave fa-2x"></i></div>
            <div class="stat-value" id="stat-balance">$0</div>
            <div class="stat-label">Total Balance</div>
          </div>
        </div>
      </div>
    </div>

    <!-- Training Status Section -->
    <div class="row g-4 mb-4">
      <div class="col-12 col-lg-6">
        <div class="card-custom card h-100" id="mode-control"></div>
      </div>
      <div class="col-12 col-lg-6">
        <div class="card-custom card h-100" id="cycle-health"></div>
      </div>
    </div>

    <!-- Performance Section -->
    <div class="row g-4 mb-4">
      <div class="col-12 col-lg-4">
        <div class="card-custom card h-100" id="training-progress"></div>
      </div>
      <div class="col-12 col-lg-4">
        <div class="card-custom card h-100" id="training-outcome"></div>
      </div>
      <div class="col-12 col-lg-4">
        <div class="card-custom card h-100" id="analytics-summary"></div>
      </div>
    </div>

    <!-- Exchange Coverage Section -->
    <div class="row g-4 mb-4">
      <div class="col-12 col-lg-6">
        <div class="card-custom card h-100" id="exchange-coverage"></div>
      </div>
      <div class="col-12 col-lg-6">
        <div class="card-custom card h-100" id="balance-history"></div>
      </div>
    </div>

    <!-- Pair Insights Section -->
    <div class="row g-4 mb-4">
      <div class="col-12 col-lg-6">
        <div class="card-custom card h-100" id="pair-insights"></div>
      </div>
      <div class="col-12 col-lg-6">
        <div class="card-custom card h-100" id="algorithm-fit"></div>
      </div>
    </div>

    <!-- Trends Section -->
    <div class="row g-4 mb-4">
      <div class="col-12 col-lg-4">
        <div class="card-custom card h-100" id="pair-trends"></div>
      </div>
      <div class="col-12 col-lg-4">
        <div class="card-custom card h-100" id="cycle-timeline"></div>
      </div>
      <div class="col-12 col-lg-4">
        <div class="card-custom card h-100" id="insight-timeline"></div>
      </div>
    </div>

    <!-- P&L and Ghost Trade Section -->
    <div class="row g-4 mb-4">
      <div class="col-12 col-lg-6">
        <div class="card-custom card h-100" id="pnl-summary"></div>
      </div>
      <div class="col-12 col-lg-6">
        <div class="card-custom card h-100" id="ghost-alignment"></div>
      </div>
    </div>

    <!-- Audit Log Section -->
    <div class="row g-4">
      <div class="col-12">
        <div class="card-custom card" id="audit-log"></div>
      </div>
    </div>
  `;
  startStatusStream();
  subscribeStatus(refreshDashboard);
  await refreshStatus();
}
