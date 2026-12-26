import { useCallback, useEffect, useRef, useState } from 'react';
import { getCases, type Case } from '../api';
import type { Mood } from '../components/botPoses';
import lines from '../data/bot-lines.json';

const STILL_WAKING_MS = 3000;

export interface Cases {
  list: Case[];
  /** What the bot says while there is no list yet. Empty when all is well. */
  problem: { mood: Mood; line: string } | null;
  failed: boolean;
  reload(): void;
}

/** Loads the cases once. Asking early also wakes the free server, which sleeps when nobody plays. */
export function useCases(): Cases {
  const [list, setList] = useState<Case[]>([]);
  const [slow, setSlow] = useState(false);
  const [failed, setFailed] = useState(false);
  const request = useRef(0);

  const reload = useCallback(() => {
    const mine = ++request.current;
    setFailed(false);
    setSlow(false);
    const timer = window.setTimeout(() => { if (mine === request.current) setSlow(true); }, STILL_WAKING_MS);
    getCases()
      .then((cases) => { if (mine === request.current) setList(cases); })
      .catch(() => { if (mine === request.current) setFailed(true); })
      .finally(() => window.clearTimeout(timer));
  }, []);

  useEffect(() => {
    reload();
    return () => { request.current += 1; };
  }, [reload]);

  const { offline, stillWaking } = lines.serviceStates;
  const state = list.length > 0 ? null : failed ? { ...offline, line: lines.casesFailed } : slow ? stillWaking : null;
  return { list, failed, reload, problem: state && { mood: state.mood as Mood, line: state.line } };
}
