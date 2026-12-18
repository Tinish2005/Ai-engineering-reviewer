import { useCallback, useEffect, useState } from 'react';
import { API } from './reviewApi';
import { waitForBackend } from './backendHealth';

export function useBackendReadiness() {
  const [status, setStatus] = useState('checking');
  const [attempt, setAttempt] = useState(0);
  const recheck = useCallback(() => {
    setStatus('checking');
    setAttempt(value => value + 1);
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    waitForBackend(`${API.replace(/\/+$/, '')}/health`, {
      signal: controller.signal,
      onWaiting: () => { if (!controller.signal.aborted) setStatus('waiting'); },
    }).then(result => {
      if (!controller.signal.aborted && result !== 'cancelled') setStatus(result);
    });
    return () => controller.abort();
  }, [attempt]);
  return { status, ready: status === 'ready', recheck };
}
