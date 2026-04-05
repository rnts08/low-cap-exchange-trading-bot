function renderSettingsForm(target) {
  target.innerHTML = `
    <h2>Settings</h2>
    <form id="settings-form">
      <label>API Key<input type="text" name="apiKey" /></label>
      <label>Allowed Pairs<input type="text" name="pairs" placeholder="NEX/USDT,BTC/USDT" /></label>
      <label>Mode<select name="mode"><option value="training">Training</option><option value="execution">Execution</option></select></label>
      <button type="submit">Save</button>
    </form>
  `;
}

function persistSettings() {
  const form = document.getElementById("settings-form");
  if (!form) return;
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    alert("Settings saved (backend integration pending).");
  });
}

export function initializeSettingsPanel() {
  const target = document.getElementById("settings-panel");
  if (!target) return;
  renderSettingsForm(target);
  persistSettings();
}
