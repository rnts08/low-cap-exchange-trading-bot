const STATUS_API = "/api/status";
const STREAM_API = "/ws/prices?stream=1";
const POLL_INTERVAL_MS = 8000;
const STREAM_RETRY_MS = 3000;

let latestStatus = null;
let streamStarted = false;
let eventSource = null;
let pollTimer = null;
let retryTimer = null;
const listeners = new Set();

async function fetchStatusSnapshot() {
  try {
    const resp = await fetch(STATUS_API);
    if (!resp.ok) {
      throw new Error(`Status ${resp.status}`);
    }
    return resp.json();
  } catch (error) {
    console.warn("Status fetch failed", error);
    return null;
  }
}

function emitStatus(status) {
  if (!status) return;
  latestStatus = status;
  listeners.forEach((listener) => {
    try {
      listener(status);
    } catch (error) {
      console.warn("Status listener failed", error);
    }
  });
}

function handleStreamPayload(raw) {
  try {
    const parsed = JSON.parse(raw);
    if (parsed?.mode && parsed?.settings) {
      emitStatus(parsed);
      stopPolling();
      return;
    }
    if (parsed?.payload?.mode && parsed?.payload?.settings) {
      emitStatus(parsed.payload);
      stopPolling();
    }
  } catch (error) {
    console.warn("Invalid stream payload", error);
  }
}

function startPolling() {
  if (pollTimer) return;
  pollTimer = window.setInterval(async () => {
    const status = await fetchStatusSnapshot();
    emitStatus(status);
  }, POLL_INTERVAL_MS);
}

function stopPolling() {
  if (!pollTimer) return;
  window.clearInterval(pollTimer);
  pollTimer = null;
}

function scheduleReconnect() {
  if (retryTimer) return;
  retryTimer = window.setTimeout(() => {
    retryTimer = null;
    openStream();
  }, STREAM_RETRY_MS);
}

function openStream() {
  if (eventSource) return;
  if (typeof window === "undefined" || typeof window.EventSource === "undefined") {
    startPolling();
    return;
  }
  eventSource = new window.EventSource(STREAM_API);
  eventSource.addEventListener("status", (event) => {
    handleStreamPayload(event.data);
  });
  eventSource.onmessage = (event) => {
    handleStreamPayload(event.data);
  };
  eventSource.onerror = () => {
    if (eventSource) {
      eventSource.close();
      eventSource = null;
    }
    startPolling();
    scheduleReconnect();
  };
}

export function startStatusStream() {
  if (streamStarted) return;
  streamStarted = true;
  startPolling();
  openStream();
  refreshStatus();
}

export function subscribeStatus(listener) {
  listeners.add(listener);
  if (latestStatus) {
    listener(latestStatus);
  }
  return () => {
    listeners.delete(listener);
  };
}

export function getLatestStatus() {
  return latestStatus;
}

export async function refreshStatus() {
  const status = await fetchStatusSnapshot();
  emitStatus(status);
  return status;
}
