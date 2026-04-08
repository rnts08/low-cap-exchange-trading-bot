const SETTINGS_API = "/api/settings";
import { getLatestStatus, refreshStatus, startStatusStream } from "./status_stream.js";

const DEFAULT_PAIR_LIMIT = 8;

async function fetchStatus() {
  const cached = getLatestStatus();
  if (cached) {
    return cached;
  }
  return refreshStatus();
}

function flattenEnabledPairs(enabledPairs) {
  if (!enabledPairs) return [];
  return Object.entries(enabledPairs).flatMap(([exchange, pairs]) =>
    (pairs || []).map((pair) => `${exchange}:${pair}`),
  );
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

function buildPairsList(target, pairs = [], selected = []) {
  const selectedSet = new Set(selected || []);
  if (!pairs.length) {
    target.innerHTML = "<p>No pairs available yet. Provide credentials to load markets.</p>";
    return;
  }
  target.innerHTML = `
    <div class="pairs-grid">
      ${pairs
        .map((entry) => {
          const exchange = entry.exchange || entry.source || "unknown";
          const pair = entry.pair || entry.market || "";
          const value = `${exchange}:${pair}`;
          const badge = `<span class="exchange-tag">${exchange}</span>`;
          return `
            <label>
              <input type="checkbox" name="pair" value="${value}" ${
            selectedSet.has(value) ? "checked" : ""
          } />
              ${badge}${pair}
            </label>
          `;
        })
        .join("")}
    </div>
    <div class="pairs-actions">
      <button type="button" id="select-all">Select all</button>
      <button type="button" id="deselect-all">Deselect all</button>
    </div>
  `;
  target.querySelector("#select-all")?.addEventListener("click", () => {
    target.querySelectorAll('input[name="pair"]').forEach((el) => {
      el.checked = true;
    });
  });
  target.querySelector("#deselect-all")?.addEventListener("click", () => {
    target.querySelectorAll('input[name="pair"]').forEach((el) => {
      el.checked = false;
    });
  });
}

function deriveDefaultPairs(status) {
  const pairs = status?.available_pairs || [];
  const enabled = flattenEnabledPairs(status?.settings?.enabled_pairs);
  if (enabled.length) {
    return enabled;
  }
  const balances = status?.balances || {};
  const selected = [];
  pairs.forEach((entry) => {
    const exchange = entry.exchange;
    const pair = entry.pair;
    if (!exchange || !pair) {
      return;
    }
    const base = pair.split(/[-/]/)[0].toUpperCase();
    const exchangeBalances = balances[exchange] || {};
    let amount = 0;
    const balanceData = exchangeBalances[base];
    if (typeof balanceData === "number") {
      amount = Number(balanceData);
    } else if (typeof balanceData === "object" && balanceData !== null) {
      amount = Number(balanceData.available || balanceData.balance || 0) + Number(balanceData.locked || balanceData.hold || 0);
    }
    if (amount > 0 && selected.length < DEFAULT_PAIR_LIMIT) {
      selected.push(`${exchange}:${pair}`);
    }
  });
  return selected.length ? selected : pairs.slice(0, DEFAULT_PAIR_LIMIT).map((entry) => `${entry.exchange}:${entry.pair}`);
}

function renderSettingsBalances(target, status) {
  if (!target) return;
  const balances = status?.balances || {};
  const entries = Object.entries(balances)
    .map(([exchange, assets]) => {
      const assetRow = Object.entries(assets || {})
        .map(([asset, data]) => {
          let available = 0;
          let locked = 0;
          if (typeof data === "number") {
            available = Number(data);
          } else if (typeof data === "object" && data !== null) {
            available = Number(data.available || data.balance || 0);
            locked = Number(data.locked || data.hold || 0);
          }
          const total = available + locked;
          return `<span class="asset-pill">${asset}: ${total.toFixed(4)}${locked > 0 ? ' 🔒' : ''}</span>`;
        })
        .join(" ");
      return `
        <div class="balance-exchange">
          <strong>${exchange}</strong>
          <div class="asset-row">${assetRow || "<em>no assets</em>"}</div>
        </div>
      `;
    })
    .join("");
  target.innerHTML = `
    <section class="stat-card settings-balance-card">
      <h3>Balances</h3>
      <div class="balance-card">${entries || "<p>No balances to display</p>"}</div>
    </section>
  `;
}

function renderExchangeSelectors(target, supported = [], enabled = []) {
  const enabledSet = new Set(enabled);
  const container = document.createElement("div");
  container.className = "exchange-selectors";
  container.innerHTML = `
    <p>Enabled exchanges:</p>
    <div class="exchange-grid">
      ${supported
        .map(
          ({ id, label }) => `
            <label>
              <input type="checkbox" name="exchange" value="${id}" ${enabledSet.has(id) ? "checked" : ""} />
              ${label}
            </label>
          `,
        )
        .join("")}
    </div>
  `;
  target.appendChild(container);
}

function renderSettingsForm(target, status, message = "") {
  const settings = status?.settings || {};
  const availablePairs = status?.available_pairs || [];
  const selectedPairs = deriveDefaultPairs(status);
  const supportedExchanges = normalizeSupportedExchanges(settings.supported_exchanges || []);
  const enabledExchanges = settings.enabled_exchanges || [];
  const primaryExchange =
    enabledExchanges[0] || supportedExchanges[0]?.id || "";
  const primaryCreds =
    (settings.exchange_credentials || {})[primaryExchange] || {};
  const mode = status?.mode || "training";
  const budgetPerPair = Number(settings.budget_per_pair ?? 100);
  const maxDrawdown = Number(settings.max_drawdown ?? 5);
  const retentionDays = Number(settings.retention_days ?? 30);
  const trainingInterval = Number(settings.training_interval ?? 1);
  const executionInterval = Number(settings.execution_interval ?? 0.5);
  const circuitBreakerSeconds = Number(settings.circuit_breaker_seconds ?? 60);
  const staleDataSeconds = Number(settings.stale_data_seconds ?? 30);
  const liveTradingEnabled = Boolean(settings.live_trading_enabled);
  target.innerHTML = `
    <h2>Settings</h2>
    <div id="settings-balances" class="settings-balances"></div>
    <form id="settings-form">
      <div class="form-grid">
        <label>Exchange
            <select id="exchange-selector" name="exchange">
            ${
              supportedExchanges.length
                ? supportedExchanges
                    .map(
                      ({ id, label }) => `
                        <option value="${id}" ${
                        primaryExchange === id ? "selected" : ""
                      }>${label}</option>
                      `,
                    )
                    .join("")
                : '<option value="" disabled>No exchanges registered</option>'
            }
          </select>
        </label>
        <label>API Key
          <input type="text" name="apiKey" value="" placeholder="${
            primaryCreds.api_key ? "Configured" : ""
          }" />
        </label>
        <label>API Secret
          <input type="password" name="apiSecret" value="" placeholder="${
            primaryCreds.api_secret ? "Configured" : ""
          }" />
        </label>
      </div>
      <div class="form-actions">
        <button type="button" id="save-api">Save API credentials</button>
      </div>
      <div class="form-section">
        <p>Limits & circuit breakers:</p>
        <div class="form-grid">
          <label>Budget / pair
            <input type="number" min="0" step="0.01" name="budgetPerPair" value="${budgetPerPair}" />
          </label>
          <label>Max drawdown (%)
            <input type="number" min="0" step="0.1" name="maxDrawdown" value="${maxDrawdown}" />
          </label>
          <label>Retention (days)
            <input type="number" min="1" step="1" name="retentionDays" value="${retentionDays}" />
          </label>
          <label>Training interval (sec)
            <input type="number" min="0.1" step="0.1" name="trainingInterval" value="${trainingInterval}" />
          </label>
          <label>Execution interval (sec)
            <input type="number" min="0.1" step="0.1" name="executionInterval" value="${executionInterval}" />
          </label>
          <label>Circuit breaker (sec)
            <input type="number" min="1" step="1" name="circuitBreakerSeconds" value="${circuitBreakerSeconds}" />
          </label>
          <label>Stale data threshold (sec)
            <input type="number" min="1" step="1" name="staleDataSeconds" value="${staleDataSeconds}" />
          </label>
          <label class="checkbox-label">Live order placement
            <input type="checkbox" name="liveTradingEnabled" ${liveTradingEnabled ? "checked" : ""} />
          </label>
        </div>
        <p class="mode-help">Keep live order placement disabled while testing. Execution mode can still validate risk and planning logic without sending orders.</p>
      </div>
      <div class="form-actions">
        <button type="button" id="save-limits">Save limits & breakers</button>
      </div>
      <div class="mode-section">
        <p>Active mode: <strong>${mode}</strong></p>
        <div class="mode-switch">
          ${["training", "execution"]
            .map(
              (modeOption) => `
                <button type="button" class="mode-button ${
                mode === modeOption ? "active" : ""
              }" data-mode="${modeOption}">
                  ${modeOption.charAt(0).toUpperCase() + modeOption.slice(1)}
                </button>
              `,
            )
            .join("")}
        </div>
        <p class="mode-help">Training mode gathers data + simulates trades; execution mode respects circuit breakers.</p>
      </div>
      <div class="form-section">
        <p>Select trading pairs to include:</p>
        <div id="pairs-container" class="pairs-container"></div>
      </div>
      <div class="form-actions">
        <button type="button" id="save-pairs">Save trade pairs</button>
      </div>
      <div class="form-section">
        <p>Algorithm parameters (optional):</p>
        <div class="algo-params-grid">
          <label>Algorithm
            <select name="algoSelect">
              <option value="momentum">Momentum</option>
              <option value="mean_reversion">Mean Reversion</option>
              <option value="grid_trading">Grid Trading</option>
              <option value="volume_spike">Volume Spike</option>
              <option value="breakout">Breakout</option>
              <option value="adaptive_rl">Adaptive RL</option>
            </select>
          </label>
          <label>Parameter
            <input type="text" name="algoParamKey" placeholder="e.g., lookback_period" />
          </label>
          <label>Value
            <input type="text" name="algoParamValue" placeholder="e.g., 10" />
          </label>
        </div>
        <div class="form-actions">
          <button type="button" id="save-algo-params">Save algorithm parameters</button>
        </div>
      </div>
    </form>
    <div id="training-control" class="training-control"></div>
    <div id="settings-message" class="settings-message">${message}</div>
  `;
  buildPairsList(
    target.querySelector("#pairs-container"),
    availablePairs,
    selectedPairs,
  );
  renderSettingsBalances(target.querySelector("#settings-balances"), status);
  renderExchangeSelectors(
    target.querySelector("#settings-form"),
    supportedExchanges,
    enabledExchanges,
  );
  renderTrainingControls(target, status?.training);
}

function getSelectedPairs(panel) {
  return Array.from(panel.querySelectorAll('input[name="pair"]:checked')).map((el) => el.value);
}

function getSelectedExchanges(panel) {
  return Array.from(panel.querySelectorAll('input[name="exchange"]:checked')).map((el) => el.value);
}

async function saveApiCredentials(panel) {
  const form = panel.querySelector("#settings-form");
  const messageEl = panel.querySelector("#settings-message");
  if (!form) return;
  const apiKey = form.apiKey.value.trim();
  const apiSecret = form.apiSecret.value.trim();
  const exchange = (form.querySelector("#exchange-selector")?.value || "").trim();
  if (!exchange) {
    if (messageEl) {
      messageEl.textContent = "Select an exchange before saving credentials.";
    }
    return;
  }
  if (!apiKey && !apiSecret) {
    if (messageEl) {
      messageEl.textContent = "Enter an API key or secret.";
    }
    return;
  }
  const payload = { exchange };
  if (apiKey) payload.api_key = apiKey;
  if (apiSecret) payload.api_secret = apiSecret;
  try {
    const resp = await fetch(SETTINGS_API, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (resp.ok && data.success) {
      await refreshSettingsPanel("API credentials saved.");
    } else if (messageEl) {
      messageEl.textContent = `Unable to save credentials: ${data.error ?? data.message}`;
    }
  } catch (error) {
    console.error("Failed to save API credentials", error);
    if (messageEl) {
      messageEl.textContent = "API credentials save failed.";
    }
  }
}

async function saveTradePairs(panel) {
  const messageEl = panel.querySelector("#settings-message");
  const selectedPairs = getSelectedPairs(panel);
  const selectedExchanges = getSelectedExchanges(panel);
  const payload = { enabled_pairs: selectedPairs, enabled_exchanges: selectedExchanges };
  try {
    const resp = await fetch(SETTINGS_API, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (resp.ok && data.success) {
      await refreshSettingsPanel("Trade pairs saved.");
    } else if (messageEl) {
      messageEl.textContent = `Unable to save trade pairs: ${data.error ?? data.message}`;
    }
  } catch (error) {
    console.error("Failed to save trade pairs", error);
    if (messageEl) {
      messageEl.textContent = "Trade pairs save failed.";
    }
  }
}

async function saveAlgoParams(panel) {
  const messageEl = panel.querySelector("#settings-message");
  const algoSelect = panel.querySelector('select[name="algoSelect"]');
  const algoParamKey = panel.querySelector('input[name="algoParamKey"]');
  const algoParamValue = panel.querySelector('input[name="algoParamValue"]');
  if (!algoSelect || !algoParamKey || !algoParamValue) return;
  const algorithm = algoSelect.value;
  const paramKey = algoParamKey.value.trim();
  const paramValue = algoParamValue.value.trim();
  if (!paramKey) {
    if (messageEl) messageEl.textContent = "Please enter a parameter name.";
    return;
  }
  const settings = window.latestStatus?.settings || {};
  const currentParams = settings.algorithm_params || {};
  const newParams = JSON.parse(JSON.stringify(currentParams));
  for (const exchange of Object.keys(settings.enabled_pairs || {})) {
    if (!newParams[exchange]) newParams[exchange] = {};
    for (const pair of settings.enabled_pairs[exchange] || []) {
      if (!newParams[exchange][pair]) newParams[exchange][pair] = {};
      if (!newParams[exchange][pair][algorithm]) newParams[exchange][pair][algorithm] = {};
      let parsedValue = paramValue;
      if (!isNaN(paramValue) && paramValue !== "") parsedValue = Number(paramValue);
      newParams[exchange][pair][algorithm][paramKey] = parsedValue;
    }
  }
  try {
    const resp = await fetch(SETTINGS_API, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ algorithm_params: newParams }),
    });
    const data = await resp.json();
    if (resp.ok && data.success) {
      if (messageEl) messageEl.textContent = `Algorithm parameters saved for ${algorithm}.`;
      await refreshStatus();
    } else {
      if (messageEl) messageEl.textContent = `Error: ${data.error ?? data.message}`;
    }
  } catch (error) {
    console.error("Failed to save algorithm params", error);
    if (messageEl) messageEl.textContent = "Failed to save algorithm parameters.";
  }
}

async function saveLimits(panel) {
  const form = panel.querySelector("#settings-form");
  const messageEl = panel.querySelector("#settings-message");
  if (!form) return;
  const payload = {
    budget_per_pair: Number(form.budgetPerPair.value),
    max_drawdown: Number(form.maxDrawdown.value),
    retention_days: Number(form.retentionDays.value),
    training_interval: Number(form.trainingInterval.value),
    execution_interval: Number(form.executionInterval.value),
    circuit_breaker_seconds: Number(form.circuitBreakerSeconds.value),
    stale_data_seconds: Number(form.staleDataSeconds.value),
    live_trading_enabled: Boolean(form.liveTradingEnabled.checked),
  };
  try {
    const resp = await fetch(SETTINGS_API, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (resp.ok && data.success) {
      await refreshSettingsPanel("Limits and circuit breakers saved.");
    } else if (messageEl) {
      messageEl.textContent = `Unable to save limits: ${data.error ?? data.message}`;
    }
  } catch (error) {
    console.error("Failed to save limits", error);
    if (messageEl) {
      messageEl.textContent = "Limits save failed.";
    }
  }
}

async function updateMode(panel, mode) {
  const messageEl = panel.querySelector("#settings-message");
  if (!mode) return;
  try {
    const resp = await fetch(SETTINGS_API, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode }),
    });
    const data = await resp.json();
    if (resp.ok && data.success) {
      await refreshSettingsPanel(`Mode switched to ${mode}.`);
    } else if (messageEl) {
      messageEl.textContent = `Mode update failed: ${data.error ?? data.message}`;
    }
  } catch (error) {
    console.error("Mode update error", error);
    if (messageEl) {
      messageEl.textContent = `Mode update failed: ${error.message}`;
    }
  }
}

async function handleTrainingToggle(panel, paused) {
  const messageEl = panel.querySelector("#settings-message");
  const action = paused ? "resume" : "pause";
  const toggle = panel.querySelector("#training-toggle");
  if (toggle) {
    toggle.disabled = true;
  }
  try {
    const resp = await fetch("/api/training", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action }),
    });
    const data = await resp.json();
    if (!resp.ok || !data.success) {
      throw new Error(data.error ?? data.message ?? "Unable to update training");
    }
    renderTrainingControls(panel, data.training);
    if (messageEl) {
      messageEl.textContent = "Training state updated.";
    }
  } catch (error) {
    console.error("Training toggle failed", error);
    if (messageEl) {
      messageEl.textContent = `Training toggle failed: ${error.message || "unknown error"}`;
    }
  } finally {
    if (toggle) {
      toggle.disabled = false;
    }
  }
}

function renderTrainingControls(panel, training) {
  const control = panel.querySelector("#training-control");
  if (!control) {
    return;
  }
  const state = training?.state ?? "stopped";
  const paused = Boolean(training?.paused);
  const error = training?.last_error ? `Last error: ${training.last_error}` : "";
  const buttonText = paused ? "Resume training" : "Pause training";
  const disabled = state === "waiting_credentials" ? "disabled" : "";
  control.innerHTML = `
    <h3>Training Control</h3>
    <p>State: <strong>${state}</strong>${paused ? " (paused)" : ""}</p>
    <p>${error}</p>
    <button type="button" id="training-toggle" ${disabled}>${buttonText}</button>
  `;
  control.querySelector("#training-toggle")?.addEventListener("click", () =>
    handleTrainingToggle(panel, paused),
  );
}

function attachSettingsHandlers(panel) {
  panel.querySelector("#save-api")?.addEventListener("click", () => saveApiCredentials(panel));
  panel.querySelector("#save-pairs")?.addEventListener("click", () => saveTradePairs(panel));
  panel.querySelector("#save-limits")?.addEventListener("click", () => saveLimits(panel));
  panel.querySelector("#save-algo-params")?.addEventListener("click", () => saveAlgoParams(panel));
  panel.querySelectorAll(".mode-button").forEach((button) => {
    button.addEventListener("click", () => updateMode(panel, button.dataset.mode));
  });
}

export async function refreshSettingsPanel(message = "") {
  const target = document.getElementById("settings-panel");
  if (!target) return;
  const status = await fetchStatus();
  renderSettingsForm(target, status, message);
  attachSettingsHandlers(target);
}

export async function initializeSettingsPanel() {
  startStatusStream();
  await refreshSettingsPanel();
}
