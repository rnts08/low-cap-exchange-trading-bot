const STATUS_API = "/api/status";
const SETTINGS_API = "/api/settings";

async function fetchStatus() {
  try {
    const resp = await fetch(STATUS_API);
    if (!resp.ok) {
      throw new Error("Unable to fetch status");
    }
    return resp.json();
  } catch (error) {
    console.warn("Settings panel could not fetch status", error);
    return null;
  }
}

function buildPairsList(target, pairs, selected) {
  if (!pairs?.length) {
    target.innerHTML = "<p>No pairs available yet. Provide credentials to load markets.</p>";
    return;
  }
  target.innerHTML = `
    <div class="pairs-grid">
      ${pairs
        .map(
          (pair) => `
          <label>
            <input type="checkbox" name="pair" value="${pair}" ${
            selected.includes(pair) ? "checked" : ""
          } />
            ${pair}
          </label>
        `,
        )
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

function renderSettingsForm(target, status) {
  const settings = status?.settings || {};
  const availablePairs = status?.available_pairs || [];
  target.innerHTML = `
    <h2>Settings</h2>
    <form id="settings-form">
      <label>API Key<input type="text" name="apiKey" value="${
        settings.api_key ?? ""
      }" /></label>
      <label>API Secret<input type="password" name="apiSecret" value="" placeholder="${
        settings.api_key ? "••••••••" : ""
      }" /></label>
      <div>
        <p>Select trading pairs to include:</p>
        <div id="pairs-container" class="pairs-container"></div>
      </div>
      <button type="submit">Save Settings</button>
    </form>
    <div id="settings-message" class="settings-message"></div>
  `;
  buildPairsList(
    target.querySelector("#pairs-container"),
    availablePairs,
    settings.enabled_pairs ?? [],
  );
}

async function persistSettings(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const messageEl = form.parentElement?.querySelector("#settings-message");
  const apiKey = form.apiKey.value.trim();
  const apiSecret = form.apiSecret.value.trim();
  const selectedPairs = Array.from(form.querySelectorAll('input[name="pair"]:checked')).map(
    (el) => el.value,
  );
  const payload = { enabled_pairs: selectedPairs };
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
      messageEl!.textContent = "Settings saved.";
      if (data.available_pairs) {
        buildPairsList(
          form.querySelector("#pairs-container"),
          data.available_pairs,
          selectedPairs,
        );
      }
    } else {
      messageEl!.textContent = `Unable to save settings: ${data.error ?? data.message}`;
    }
  } catch (error) {
    console.error("Failed to save settings", error);
    messageEl!.textContent = "Settings save failed.";
  }
}

export async function initializeSettingsPanel() {
  const target = document.getElementById("settings-panel");
  if (!target) return;
  const status = await fetchStatus();
  renderSettingsForm(target, status);
  const form = target.querySelector("#settings-form");
  if (!form) return;
  form.addEventListener("submit", persistSettings);
}
