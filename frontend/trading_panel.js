function renderTradeTable(target) {
  target.innerHTML = `
    <h2>Trades</h2>
    <table>
      <thead>
        <tr><th>Pair</th><th>Side</th><th>Price</th><th>Quantity</th></tr>
      </thead>
      <tbody>
        <tr><td>NEX/USDT</td><td>Buy</td><td>0.95000000</td><td>1.00000000</td></tr>
      </tbody>
    </table>
  `;
}

function drawSimulatedTrades(target) {
  const overlay = document.createElement("div");
  overlay.className = "simulation-overlay";
  overlay.textContent = "Simulated trades running (training mode)";
  target.appendChild(overlay);
}

function showActiveTrades() {
  const panel = document.getElementById("trading-panel");
  if (!panel) return;
  renderTradeTable(panel);
  drawSimulatedTrades(panel);
}

export function initializeTradingPanel() {
  showActiveTrades();
}
