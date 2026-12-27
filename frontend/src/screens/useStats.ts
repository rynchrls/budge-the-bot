import { useCallback, useEffect, useState } from 'react';
import { getStats, type Stats } from '../api';

/** Loads the live numbers each time the scoreboard opens. */
export function useStats() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let left = false;
    getStats()
      .then((loaded) => { if (!left) setStats(loaded); })
      .catch(() => { if (!left) setFailed(true); });
    return () => { left = true; };
  }, [attempt]);

  const reload = useCallback(() => { setFailed(false); setAttempt((n) => n + 1); }, []);
  return { stats, failed, reload };
}
