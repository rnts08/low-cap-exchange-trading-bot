import { formatDecimal, buildSparkline } from "./utils.js";

const STATUS_API = "/api/status";

async function fetchStatus() {
  try {
    const resp = await fetch(STATUS_API);
    if (!resp.ok) {
      throw new Error(`Status ${resp.status}`);
    }
    return resp.json();
  } catch (error) {
    console.warn("Trading panel status fetch failed", error);
    return null;
  }
}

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

async function refreshTradingPanel() {
  const panel = document.getElementById("trading-panel");
  if (!panel) return;
  panel.innerHTML = `
    <div class="trading-column">
      <div id="trades-section"></div>
      <div id="performance-section"></div>
    </div>
  `;
  const tradesSection = panel.querySelector("#trades-section");
  const performanceSection = panel.querySelector("#performance-section");
  const status = await fetchStatus();
  if (tradesSection) {
    renderTradeTable(tradesSection, status?.recent_trades);
    drawSimulatedTrades(tradesSection, status?.training);
  }
  renderPerformanceCharts(performanceSection, status);
}

export function initializeTradingPanel() {
  refreshTradingPanel();
}
