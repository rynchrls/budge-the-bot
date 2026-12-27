import { useCallback, useEffect, useRef, useState } from 'react';
import { typingTime, type ChatLine } from '../components/Conversation';
import type { Replay } from '../data/replays';
import { TIMING } from './useGame';

/** A message moves like in the game: it slides over, he reads, he answers, the stamp lands. Then it waits. */
export type ReplayPhase = 'intro' | 'slide' | 'read' | 'react' | 'stamp' | 'done';

export function useReplay(replay: Replay) {
  const [turn, setTurn] = useState(0);
  const [phase, setPhase] = useState<ReplayPhase>('intro');
  const timers = useRef<number[]>([]);
  const stop = useCallback(() => { timers.current.forEach(window.clearTimeout); timers.current = []; }, []);
  useEffect(() => stop, [stop]);

  const waiting = phase === 'intro' || phase === 'done';
  const isLast = turn === replay.turns.length - 1;

  /** Play the next message. It ignores presses while one is playing. */
  const next = () => {
    if (!waiting || (phase === 'done' && isLast)) return;
    const n = phase === 'intro' ? 0 : turn + 1;
    stop();
    setTurn(n);
    setPhase('slide');
    let at = 0;
    const then = (ms: number, to: ReplayPhase) => { at += ms; timers.current.push(window.setTimeout(() => setPhase(to), at)); };
    then(TIMING.slide, 'read');
    then(TIMING.read, 'react');
    then(Math.max(TIMING.react, typingTime(replay.turns[n].reply)), 'stamp');
    then(TIMING.hold, 'done');
  };

  const chat: ChatLine[] = phase === 'intro' ? [] : replay.turns.slice(0, turn + 1).flatMap((t, i) => {
    const past = i < turn;
    const lines: ChatLine[] = [{ id: i * 3 + 1, who: 'you', text: t.message, english: t.english }];
    if (past || ['react', 'stamp', 'done'].includes(phase)) lines.push({ id: i * 3 + 2, who: 'bot', text: t.reply });
    if (past || ['stamp', 'done'].includes(phase)) lines.push({ id: i * 3 + 3, who: 'stamp', outcome: t.outcome });
    return lines;
  });

  return { phase, turn: replay.turns[turn], waiting, isLast, chat, next };
}
