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
    console.warn("Dashboard status fetch failed", error);
    return null;
  }
}

function renderBalanceSummary(target, status) {
  const balances = status?.balances ?? {};
  target.innerHTML = `
    <div class="balance-card">
      <h2>Balances</h2>
      <p>USDT: ${formatDecimal(balances.USDT ?? "--")}</p>
      <p>NEX: ${formatDecimal(balances.NEX ?? "--")}</p>
      <p>Mode: ${status?.mode ?? "unknown"}</p>
      <p>Available markets: ${status?.available_pairs?.length ?? 0}</p>
    </div>
  `;
}

function renderCharts(target, status) {
  const snapshotCount = status?.snapshots?.length ?? 0;
  target.innerHTML = `
    <h3>Portfolio Snapshots</h3>
    <p>${snapshotCount} snapshots stored</p>
    <div class="chart">Corrections: ${snapshotCount ? "active" : "warming up"}</div>
  `;
}

function renderTrainingProgress(target, status) {
  const avgSlippage = Number(status?.analytics_summary?.avg_slippage) || 0;
  const progress = Math.min(100, avgSlippage * 10);
  target.innerHTML = `
    <h3>Training Progress</h3>
    <progress value="${progress}" max="100"></progress>
    <p>Average slippage: ${avgSlippage ? formatDecimal(avgSlippage) : "n/a"}</p>
  `;
}

function renderJobStatus(target, status) {
  const jobs = status?.background_jobs ?? [];
  if (!jobs.length) {
    target.innerHTML = `<h3>Background Jobs</h3><p>Awaiting workload data.</p>`;
    return;
  }
  target.innerHTML = `
    <h3>Background Jobs</h3>
    <ul>
      ${jobs
        .map(
          (job) => `
            <li>
              <strong>${job.mode}</strong> (started ${new Date(job.started).toLocaleString()})
              <p>Status: ${job.metadata.status || "idle"}</p>
              <p>Pairs: ${job.metadata.pairs ? job.metadata.pairs.join(", ") : "---"}</p>
            </li>
          `,
        )
        .join("")}
    </ul>
  `;
}

function renderAuditLog(target, status) {
  const actions = status?.recent_actions ?? [];
  const items = actions
    .map(
      (action) =>
        `<li>${new Date(action.timestamp).toLocaleString()} – <strong>${action.action}</strong> ${JSON.stringify(
          action.detail,
        )}</li>`,
    )
    .join("");
  target.innerHTML = `
    <h3>Audit Log</h3>
    <ul>${items || "<li>No actions recorded yet.</li>"}</ul>
  `;
}

export async function initializeDashboard() {
  const dashboard = document.getElementById("dashboard");
  if (!dashboard) return;
  dashboard.innerHTML = `
    <div id="balance-summary"></div>
    <div id="job-status"></div>
    <div id="portfolio-chart"></div>
    <div id="training-progress"></div>
    <div id="audit-log" class="audit-log"></div>
  `;
  const status = await fetchStatus();
  const summaryTarget = document.getElementById("balance-summary");
  const jobsTarget = document.getElementById("job-status");
  const chartTarget = document.getElementById("portfolio-chart");
  const progressTarget = document.getElementById("training-progress");
  const auditTarget = document.getElementById("audit-log");
  renderBalanceSummary(summaryTarget, status);
  renderJobStatus(jobsTarget, status);
  renderCharts(chartTarget, status);
  renderTrainingProgress(progressTarget, status);
  renderAuditLog(auditTarget, status);

  const statusEl = document.getElementById("api-status");
  if (statusEl) {
    statusEl.textContent = status ? "API Status: Connected" : "API Status: offline";
  }
}
