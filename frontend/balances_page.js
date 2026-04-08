import { formatDecimal } from "./utils.js";
import { refreshStatus, startStatusStream, subscribeStatus } from "./status_stream.js";

const SETTINGS_API = "/api/settings";
const MARKET_API = "/api/market";

let latestStatus = null;
let activeCoin = null;
let marketDataCache = {};
let selectedPairIndex = 0;

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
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

function exchangeLabel(status, exchange) {
  const supported = normalizeSupportedExchanges(status?.settings?.supported_exchanges || []);
  const descriptor = supported.find((entry) => entry.id === exchange);
  return descriptor?.label || exchange;
}

function pairIncludesToken(pair, token) {
  if (!pair || !token) {
    return false;
  }
  const [base, quote] = String(pair).toUpperCase().split("/");
  const target = token.toUpperCase();
  return base === target || quote === target;
}

function positiveBalances(status) {
  const balances = status?.balances || {};
  const entries = [];
  Object.entries(balances).forEach(([exchange, assets]) => {
    Object.entries(assets || {}).forEach(([token, data]) => {
      let available = 0;
      let locked = 0;
      if (typeof data === "number") {
        available = Number(data);
        locked = 0;
      } else if (typeof data === "object" && data !== null) {
        available = Number(data.available || data.balance || 0);
        locked = Number(data.locked || data.hold || 0);
      } else {
        return;
      }
      const total = available + locked;
      if (!Number.isFinite(total) || total <= 0) {
        return;
      }
      entries.push({
        exchange,
        token: String(token).toUpperCase(),
        amount: total,
        available,
        locked,
      });
    });
  });
  entries.sort((first, second) => {
    if (first.exchange === second.exchange) {
      return first.token.localeCompare(second.token);
    }
    return first.exchange.localeCompare(second.exchange);
  });
  return entries;
}

function relatedPairsForToken(status, exchange, token) {
  const related = new Set();
  const available = status?.available_pairs || [];
  const enabled = (status?.settings?.enabled_pairs || {})[exchange] || [];
  const trained = (status?.training?.pairs || {})[exchange] || [];
  available.forEach((entry) => {
    if (entry.exchange !== exchange || !pairIncludesToken(entry.pair, token)) {
      return;
    }
    related.add(entry.pair);
  });
  [...enabled, ...trained].forEach((pair) => {
    if (pairIncludesToken(pair, token)) {
      related.add(pair);
    }
  });
  return Array.from(related).sort();
}

function buildCoinDetails(status, exchange, token) {
  const pairSummary = Object.entries(status?.training?.pair_summary || {})
    .filter(([pair, info]) => pairIncludesToken(pair, token) && (!info?.exchange || info.exchange === exchange))
    .map(([pair, info]) => ({ pair, ...info }))
    .sort((first, second) => (Number(second.score) || 0) - (Number(first.score) || 0));
  const insightRows = (status?.training?.insight_history || [])
    .filter((entry) => entry.exchange === exchange && pairIncludesToken(entry.pair, token))
    .slice(-12)
    .reverse();
  const ghostRows = (status?.training?.ghost_trades || [])
    .filter((entry) => entry.exchange === exchange && pairIncludesToken(entry.pair, token))
    .slice(-16)
    .reverse();
  const tradeRows = (status?.recent_trades || [])
    .filter((entry) => entry.exchange === exchange && pairIncludesToken(entry.pair, token))
    .slice(0, 12);
  const analyticsRows = (status?.analytics || [])
    .filter((entry) => pairIncludesToken(entry.pair, token))
    .slice(0, 12);
  const balanceData = (status?.balances?.[exchange] || {})[token];
  let available = 0;
  let locked = 0;
  if (typeof balanceData === "number") {
    available = Number(balanceData);
    locked = 0;
  } else if (typeof balanceData === "object" && balanceData !== null) {
    available = Number(balanceData.available || balanceData.balance || 0);
    locked = Number(balanceData.locked || balanceData.hold || 0);
  }
  const relatedPairs = relatedPairsForToken(status, exchange, token);
  const pair = relatedPairs.length ? relatedPairs[selectedPairIndex] : null;
  const marketCacheKey = pair ? `${exchange}:${pair}` : null;
  const marketData = marketCacheKey ? marketDataCache[marketCacheKey] : null;
  return { pairSummary, insightRows, ghostRows, tradeRows, analyticsRows, available, locked, marketData, relatedPairs, selectedPairIndex, pair };
}

function renderBalancesList(status) {
  const target = document.getElementById("balances-list");
  if (!target) {
    return;
  }
  const entries = positiveBalances(status);
  if (!entries.length) {
    target.innerHTML = "<p>No balances above 0.00000000 detected.</p>";
    return;
  }
  const byExchange = {};
  entries.forEach((entry) => {
    byExchange[entry.exchange] = byExchange[entry.exchange] || [];
    byExchange[entry.exchange].push(entry);
  });
  const exchangeSections = Object.entries(byExchange)
    .sort(([left], [right]) => left.localeCompare(right))
    .map(([exchange, coins]) => {
      const rows = coins
        .map(
          (coin) => `
            <button type="button" class="balance-token-button" data-exchange="${escapeHtml(coin.exchange)}" data-token="${escapeHtml(coin.token)}">
              <span class="token-symbol">${escapeHtml(coin.token)}</span>
              <span class="token-amount">${coin.amount.toFixed(8)}${coin.locked > 0 ? ' <span class="locked-badge">🔒</span>' : ''}</span>
            </button>
          `,
        )
        .join("");
      return `
        <article class="exchange-balance-card">
          <div class="exchange-balance-header">
            <h3>${escapeHtml(exchangeLabel(status, exchange))}</h3>
            <span>${coins.length} token${coins.length === 1 ? "" : "s"}</span>
          </div>
          <div class="balance-token-grid">${rows}</div>
        </article>
      `;
    })
    .join("");
  target.innerHTML = exchangeSections;
}

function renderCoinModal(status) {
  const modal = document.getElementById("coin-modal");
  const body = document.getElementById("coin-modal-body");
  if (!modal || !body || !activeCoin || !status) {
    return;
  }
  const exchange = activeCoin.exchange;
  const token = activeCoin.token;
  const relatedPairs = relatedPairsForToken(status, exchange, token);
  const enabledPairs = new Set((status?.settings?.enabled_pairs || {})[exchange] || []);
  const details = buildCoinDetails(status, exchange, token);
  const totalBalance = details.available + details.locked;
  const pairSummaryRows = details.pairSummary
    .slice(0, 10)
    .map(
      (entry) => `
        <li>
          <strong>${escapeHtml(entry.pair)}</strong>
          <span class="audit-detail-row">${escapeHtml(entry.algorithm || "n/a")} · score ${formatDecimal(entry.score || 0)}</span>
        </li>
      `,
    )
    .join("");
  const tradeRows = details.tradeRows
    .map(
      (trade) => `
        <tr>
          <td>${escapeHtml(trade.pair || "-")}</td>
          <td>${escapeHtml(String(trade.side || "unknown").toUpperCase())}</td>
          <td>${formatDecimal(trade.price)}</td>
          <td>${formatDecimal(trade.quantity)}</td>
        </tr>
      `,
    )
    .join("");
  const ghostRows = details.ghostRows
    .map((entry) => {
      const actual = entry.actual_trade || {};
      const best = entry.best_algorithm || {};
      return `
        <tr>
          <td>${escapeHtml(entry.pair || "-")}</td>
          <td>${escapeHtml(String(actual.side || "unknown").toUpperCase())}</td>
          <td>${formatDecimal(actual.price)}</td>
          <td>${formatDecimal(entry.ghost_predicted_price)}</td>
          <td>${formatDecimal(entry.ghost_actual_price)}</td>
          <td>${escapeHtml(best.algorithm || "n/a")} / ${escapeHtml(String(best.side || "hold").toUpperCase())}</td>
          <td>${escapeHtml(entry.alignment || "unknown")}</td>
        </tr>
      `;
    })
    .join("");
  const insightRows = details.insightRows
    .map(
      (entry) => `
        <li>
          <strong>${escapeHtml(entry.pair)} · ${escapeHtml(entry.algorithm)}</strong>
          <span class="audit-detail-row">${escapeHtml(JSON.stringify(entry.result || {}))}</span>
        </li>
      `,
    )
    .join("");
  const analyticsRows = details.analyticsRows
    .map(
      (entry) => `
        <li>
          <strong>${escapeHtml(entry.metric || "metric")}</strong>
          <span class="audit-detail-row">${escapeHtml(entry.pair || "-")} · ${formatDecimal(entry.value)}</span>
        </li>
      `,
    )
    .join("");
  const marketData = details.marketData;
  const orderbookRows = marketData?.orderbook ? _renderOrderbookRows(marketData.orderbook) : "";
  const tradebookRows = marketData?.tradebook ? _renderTradebookRows(marketData.tradebook) : "";

  function _renderOrderbookRows(orderbook) {
    const bids = (orderbook.bids || []).slice(0, 10).map((b) => `<tr class="bid-row"><td>${formatDecimal(b.price)}</td><td>${formatDecimal(b.quantity)}</td></tr>`).join("");
    const asks = (orderbook.asks || []).slice(0, 10).map((a) => `<tr class="ask-row"><td>${formatDecimal(a.price)}</td><td>${formatDecimal(a.quantity)}</td></tr>`).join("");
    return { bids, asks };
  }

  function _renderTradebookRows(tradebook) {
    return tradebook.map((t) => `<tr><td>${escapeHtml(String(t.side || "unknown").toUpperCase())}</td><td>${formatDecimal(t.price)}</td><td>${formatDecimal(t.quantity)}</td></tr>`).join("");
  }

  const ob = orderbookRows;
  const tb = tradebookRows;
  const currentPair = details.pair;
  const pairNav = details.relatedPairs.length > 1 ? `
    <div class="pair-navigation">
      <button type="button" class="pair-nav-btn" data-dir="-1">&#9664;</button>
      <span class="current-pair">${escapeHtml(currentPair || "-")} (${details.selectedPairIndex + 1}/${details.relatedPairs.length})</span>
      <button type="button" class="pair-nav-btn" data-dir="1">&#9654;</button>
    </div>
  ` : `<span class="current-pair">${escapeHtml(currentPair || "-")}</span>`;
  body.innerHTML = `
    <div class="coin-detail-grid">
      <article class="coin-detail-block">
        <h3>${escapeHtml(token)} on ${escapeHtml(exchangeLabel(status, exchange))}</h3>
        ${pairNav}
        <p>Total: <strong>${totalBalance.toFixed(8)}</strong>${details.locked > 0 ? ` <span class="locked-badge">🔒 ${details.locked.toFixed(8)} locked</span>` : ''}</p>
        <p>Available: <strong>${details.available.toFixed(8)}</strong></p>
        <p class="stat-note">Mode: ${escapeHtml(status?.mode || "training")} · Training state: ${escapeHtml(status?.training?.state || "idle")}</p>
      </article>
      <article class="coin-detail-block">
        <h4>Coin pair settings</h4>
        <p class="stat-note">Enable or disable pairs for this coin on this exchange.</p>
        <form id="coin-settings-form">
          <div class="coin-pair-settings">
            ${
              relatedPairs.length
                ? relatedPairs
                    .map(
                      (pair) => `
                        <label>
                          <input type="checkbox" name="coinPair" value="${escapeHtml(pair)}" ${enabledPairs.has(pair) ? "checked" : ""} />
                          ${escapeHtml(pair)}
                        </label>
                      `,
                    )
                    .join("")
                : "<p>No market pairs found for this coin.</p>"
            }
          </div>
          <div class="form-actions">
            <button type="submit" ${relatedPairs.length ? "" : "disabled"}>Save coin settings</button>
          </div>
        </form>
        <div id="coin-settings-message" class="settings-message"></div>
      </article>
    </div>
    <div class="coin-detail-grid">
      <article class="coin-detail-block">
        <h4>Best algorithm by pair</h4>
        <ul class="analytics-list">
          ${pairSummaryRows || "<li>No algorithm summary for this coin yet.</li>"}
        </ul>
      </article>
      <article class="coin-detail-block">
        <h4>Recent live trades</h4>
        <div class="trade-table-wrapper">
          <table>
            <thead>
              <tr>
                <th>Pair</th>
                <th>Side</th>
                <th>Price</th>
                <th>Qty</th>
              </tr>
            </thead>
            <tbody>
              ${tradeRows || '<tr><td colspan="4">No recent trades for this coin.</td></tr>'}
            </tbody>
          </table>
        </div>
      </article>
    </div>
    ${marketData ? `
    <div class="coin-detail-grid">
      <article class="coin-detail-block">
        <h4>Exchange orderbook</h4>
        <div class="orderbook-grid">
          <div class="orderbook-side">
            <h5>Bids</h5>
            <table>
              <thead><tr><th>Price</th><th>Qty</th></tr></thead>
              <tbody>${ob.bids || '<tr><td colspan="2">No bids</td></tr>'}</tbody>
            </table>
          </div>
          <div class="orderbook-side">
            <h5>Asks</h5>
            <table>
              <thead><tr><th>Price</th><th>Qty</th></tr></thead>
              <tbody>${ob.asks || '<tr><td colspan="2">No asks</td></tr>'}</tbody>
            </table>
          </div>
        </div>
      </article>
      <article class="coin-detail-block">
        <h4>Exchange tradebook</h4>
        <div class="trade-table-wrapper">
          <table>
            <thead>
              <tr>
                <th>Side</th>
                <th>Price</th>
                <th>Qty</th>
              </tr>
            </thead>
            <tbody>
              ${tb || '<tr><td colspan="3">No trades</td></tr>'}
            </tbody>
          </table>
        </div>
      </article>
    </div>
    ` : ''}
    <article class="coin-detail-block">
      <h4>Ghost vs market (coin only)</h4>
      <div class="trade-table-wrapper">
        <table>
          <thead>
            <tr>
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
            ${ghostRows || '<tr><td colspan="7">No ghost-trade comparisons for this coin.</td></tr>'}
          </tbody>
        </table>
      </div>
    </article>
    <div class="coin-detail-grid">
      <article class="coin-detail-block">
        <h4>Insight history (coin only)</h4>
        <ul class="analytics-list">
          ${insightRows || "<li>No insights for this coin yet.</li>"}
        </ul>
      </article>
      <article class="coin-detail-block">
        <h4>Recent analytics records</h4>
        <ul class="analytics-list">
          ${analyticsRows || "<li>No analytics records for this coin yet.</li>"}
        </ul>
      </article>
    </div>
  `;
  body.querySelector("#coin-settings-form")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    await saveCoinSettings(exchange, token, relatedPairs);
  });
  body.querySelectorAll(".pair-nav-btn").forEach((btn) => {
    btn.addEventListener("click", (e) => selectPair(parseInt(e.target.dataset.dir, 10)));
  });
  modal.classList.remove("hidden-page");
}

async function saveCoinSettings(exchange, token, relatedPairs) {
  const status = latestStatus;
  if (!status) {
    return;
  }
  const messageEl = document.getElementById("coin-settings-message");
  const checkedPairs = Array.from(
    document.querySelectorAll('#coin-settings-form input[name="coinPair"]:checked'),
  ).map((entry) => entry.value);
  const settings = status.settings || {};
  const existingEnabled = settings.enabled_pairs || {};
  const nextMap = {};
  Object.entries(existingEnabled).forEach(([name, pairs]) => {
    nextMap[name] = Array.from(new Set(pairs || []));
  });
  const relatedSet = new Set(relatedPairs || []);
  const preservedPairs = (nextMap[exchange] || []).filter((pair) => !relatedSet.has(pair));
  nextMap[exchange] = Array.from(new Set([...preservedPairs, ...checkedPairs]));
  const enabledExchangeSet = new Set(settings.enabled_exchanges || []);
  enabledExchangeSet.add(exchange);
  const enabledPairsPayload = Object.entries(nextMap).flatMap(([name, pairs]) =>
    (pairs || []).map((pair) => `${name}:${pair}`),
  );
  try {
    const response = await fetch(SETTINGS_API, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        enabled_exchanges: Array.from(enabledExchangeSet),
        enabled_pairs: enabledPairsPayload,
      }),
    });
    const payload = await response.json();
    if (!response.ok || !payload.success) {
      throw new Error(payload.error || payload.message || "Unable to save coin settings");
    }
    if (messageEl) {
      messageEl.textContent = `${token} pair settings saved.`;
    }
    await refreshStatus();
  } catch (error) {
    if (messageEl) {
      messageEl.textContent = `Save failed: ${error.message}`;
    }
  }
}

function openCoinModal(exchange, token) {
  activeCoin = { exchange, token };
  selectedPairIndex = 0;
  fetchMarketData(exchange, token);
  renderCoinModal(latestStatus);
}

function selectPair(direction) {
  if (!latestStatus || !activeCoin) return;
  const pairs = relatedPairsForToken(latestStatus, activeCoin.exchange, activeCoin.token);
  if (!pairs.length) return;
  selectedPairIndex = (selectedPairIndex + direction + pairs.length) % pairs.length;
  fetchMarketData(activeCoin.exchange, activeCoin.token);
  renderCoinModal(latestStatus);
}

async function fetchMarketData(exchange, token) {
  const pairs = relatedPairsForToken(latestStatus, exchange, token);
  if (!pairs.length) {
    return;
  }
  const pair = pairs[selectedPairIndex];
  const cacheKey = `${exchange}:${pair}`;
  if (marketDataCache[cacheKey]) {
    return;
  }
  try {
    const resp = await fetch(`${MARKET_API}?exchange=${encodeURIComponent(exchange)}&pair=${encodeURIComponent(pair)}`);
    const data = await resp.json();
    if (data.success) {
      marketDataCache[cacheKey] = data;
      if (activeCoin?.exchange === exchange && activeCoin?.token === token) {
        renderCoinModal(latestStatus);
      }
    }
  } catch (err) {
    console.error("Failed to fetch market data:", err);
  }
}

function closeCoinModal() {
  activeCoin = null;
  const modal = document.getElementById("coin-modal");
  modal?.classList.add("hidden-page");
}

export function renderBalancesPage(status) {
  latestStatus = status;
  if (!status) {
    return;
  }
  renderBalancesList(status);
  if (activeCoin) {
    renderCoinModal(status);
  }
}

export function initializeBalancesPage() {
  const page = document.getElementById("balances-page");
  if (!page) {
    return;
  }
  page.innerHTML = `
    <div class="balances-page-wrap">
      <h2>Exchange balances</h2>
      <p class="stat-note">Shows all tokens with balances above 0.00000000 across enabled exchanges. Click a token for coin-specific training, ghost-trade, and settings details.</p>
      <div id="balances-list"></div>
    </div>
    <div id="coin-modal" class="coin-modal hidden-page" aria-hidden="true">
      <div class="coin-modal-backdrop" data-modal-close="1"></div>
      <div class="coin-modal-card" role="dialog" aria-modal="true" aria-label="Coin details">
        <button type="button" class="coin-modal-close" data-modal-close="1">Close</button>
        <div id="coin-modal-body"></div>
      </div>
    </div>
  `;
  page.addEventListener("click", (event) => {
    const target = event.target;
    const closeTrigger = target.closest("[data-modal-close='1']");
    if (closeTrigger) {
      closeCoinModal();
      return;
    }
    const tokenButton = target.closest(".balance-token-button");
    if (!tokenButton) {
      return;
    }
    openCoinModal(tokenButton.dataset.exchange, tokenButton.dataset.token);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closeCoinModal();
    }
  });
  startStatusStream();
  subscribeStatus(renderBalancesPage);
  refreshStatus();
}
