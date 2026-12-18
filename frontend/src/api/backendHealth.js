// Health checks are intentionally separate from review/refactor submissions.
// A healthy HTTP endpoint does not guarantee that downstream AI tools are healthy.
export async function probeBackend(url, { signal, fetcher = globalThis.fetch, timeoutMs = 12000 } = {}) {
  if (signal?.aborted) return false;
  const controller = new AbortController();
  const abort = () => controller.abort();
  signal?.addEventListener('abort', abort, { once: true });
  const timer = setTimeout(abort, timeoutMs);
  try {
    const response = await fetcher(url, {
      method: 'GET', cache: 'no-store', signal: controller.signal,
      headers: { Accept: 'application/json' },
    });
    if (!response.ok) return false;
    const payload = await response.json();
    return !controller.signal.aborted && payload?.status === 'ok';
  } catch {
    // A cold-start HTML page, CORS error, timeout, or invalid JSON is not readiness.
    return false;
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener('abort', abort);
  }
}

function delay(ms, signal) {
  return new Promise(resolve => {
    if (signal?.aborted) { resolve(); return; }
    const done = () => { clearTimeout(timer); signal?.removeEventListener('abort', done); resolve(); };
    const timer = setTimeout(done, ms);
    signal?.addEventListener('abort', done, { once: true });
  });
}

export async function waitForBackend(url, {
  signal, maxWaitMs = 120000, intervalMs = 3000, probeTimeoutMs = 12000,
  probe = probeBackend, pause = delay, now = Date.now, onWaiting = () => {},
} = {}) {
  const deadline = now() + maxWaitMs;
  while (!signal?.aborted && now() < deadline) {
    const ready = await probe(url, { signal, timeoutMs: Math.min(probeTimeoutMs, deadline - now()) });
    if (signal?.aborted) return 'cancelled';
    if (ready) return 'ready';
    if (now() >= deadline) break;
    onWaiting();
    await pause(Math.min(intervalMs, deadline - now()), signal);
  }
  return signal?.aborted ? 'cancelled' : 'unavailable';
}
