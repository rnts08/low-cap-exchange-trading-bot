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
    <h2>Trades</h2>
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

async function showActiveTrades() {
  const panel = document.getElementById("trading-panel");
  if (!panel) return;
  const status = await fetchStatus();
  renderTradeTable(panel, status?.recent_trades);
  drawSimulatedTrades(panel, status?.training);
}

export function initializeTradingPanel() {
  showActiveTrades();
}
