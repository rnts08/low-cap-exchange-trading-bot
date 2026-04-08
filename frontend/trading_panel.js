import { formatDecimal, buildSparkline } from "./utils.js";
import { subscribeStatus, refreshStatus, startStatusStream } from "./status_stream.js";

function renderTradeTable(target, trades = []) {
  const rows = (trades || [])
    .slice(0, 10)
    .map((trade) => {
      const pair = trade.pair || trade.cur || trade.market || "unknown";
      const side = (trade.side || trade.type || "unknown").toUpperCase();
      const price =
        trade.price ?? trade.rate ?? trade.avg_price ?? trade.trade_price ?? "--";
      const quantity = trade.qty ?? trade.quantity ?? trade.amount ?? "--";
      const timestamp = trade.timestamp || trade.created || trade.time || "";
      const formattedTime = timestamp ? new Date(timestamp).toLocaleString() : "";
      return `
        <tr>
          <td>${pair}</td>
          <td>${side}</td>
          <td>${formatDecimal(price)}</td>
          <td>${formatDecimal(quantity)}</td>
          <td>${formattedTime}</td>
        </tr>
      `;
    })
    .join("");
  target.innerHTML = `
    <article class="stat-card">
      <h3>Recent trades</h3>
      <div class="trade-table-wrapper">
        <table>
          <thead>
            <tr>
              <th>Pair</th>
              <th>Side</th>
              <th>Price</th>
              <th>Quantity</th>
              <th>When</th>
            </tr>
          </thead>
          <tbody>
            ${rows || '<tr><td colspan="5">No trades yet.</td></tr>'}
          </tbody>
        </table>
      </div>
    </article>
  `;
}

function drawSimulatedTrades(target, training) {
  if (!training || training.state !== "running") {
    return;
  }
  const overlay = document.createElement("div");
  overlay.className = "simulation-overlay";
  overlay.textContent = "Simulated trades running (training mode)";
  target.appendChild(overlay);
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

function renderGhostTradeReview(target, status) {
  if (!target) return;
  const training = status?.training || {};
  const rows = (training?.ghost_trades || [])
    .slice(-12)
    .reverse()
    .map((entry) => {
      const actual = entry.actual_trade || {};
      const algo = entry.best_algorithm || {};
      const actualSide = (actual.side || "n/a").toUpperCase();
      const suggested = (algo.side || "hold").toUpperCase();
      const alignment = entry.alignment || "unknown";
      const cssClass = alignment === "match" ? "align-match" : alignment === "mismatch" ? "align-mismatch" : "align-unknown";
      return `
        <tr>
          <td>${entry.exchange || "-"}</td>
          <td>${entry.pair || "-"}</td>
          <td>${actualSide}</td>
          <td>${formatDecimal(actual.price)}</td>
          <td>${formatDecimal(entry.ghost_predicted_price)}</td>
          <td>${formatDecimal(entry.ghost_actual_price)}</td>
          <td>${algo.algorithm || "n/a"} / ${suggested}</td>
          <td><span class="${cssClass}">${alignment}</span></td>
        </tr>
      `;
    })
    .join("");
  const alignment = training?.ghost_alignment || {};
  target.innerHTML = `
    <article class="stat-card">
      <h3>Ghost vs market trade review</h3>
      <p class="stat-note">Match: ${alignment.matches || 0} · Mismatch: ${alignment.mismatches || 0} · Unknown: ${alignment.unknown || 0}</p>
      <div class="trade-table-wrapper">
        <table>
          <thead>
            <tr>
              <th>Exchange</th>
              <th>Pair</th>
              <th>Real side</th>
              <th>Real price</th>
              <th>Ghost bid</th>
              <th>Ghost ask</th>
              <th>Best algo</th>
              <th>Align</th>
            </tr>
          </thead>
          <tbody>
            ${rows || '<tr><td colspan="8">Waiting for training cycle comparisons.</td></tr>'}
          </tbody>
        </table>
      </div>
    </article>
  `;
}

export function refreshTradingPanel(status) {
  const panel = document.getElementById("trading-panel");
  if (!panel || !status) return;
  const tradesSection = panel.querySelector("#trades-section");
  const performanceSection = panel.querySelector("#performance-section");
  const ghostReviewSection = panel.querySelector("#ghost-review-section");
  if (tradesSection) {
    renderTradeTable(tradesSection, status?.recent_trades);
    drawSimulatedTrades(tradesSection, status?.training);
  }
  renderPerformanceCharts(performanceSection, status);
  renderGhostTradeReview(ghostReviewSection, status);
}

export function initializeTradingPanel() {
  const panel = document.getElementById("trading-panel");
  if (!panel) return;
  panel.innerHTML = `
    <div class="trading-column">
      <div id="trades-section"></div>
      <div id="performance-section"></div>
      <div id="ghost-review-section"></div>
    </div>
  `;
  startStatusStream();
  subscribeStatus(refreshTradingPanel);
  refreshStatus();
}
