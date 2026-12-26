import { memo, useCallback, useEffect, useRef, useState } from 'react';
import { BotFigure } from './BotFigure';
import type { Look, Mood } from './botPoses';
import lines from '../data/bot-lines.json';
import './bot.css';

interface Act { mood: Mood; quip: string }

export interface BotProps {
  mood: Mood;
  talking?: boolean;
  /** Short bubble above his head. Poking and idle habits can replace it for a moment. */
  say?: string;
  tieColor?: string;
}

const HABIT_EVERY = 5200;
const HABIT_LASTS = 1900;
const SLEEP_AFTER = 23000;
const POKE_WINDOW = 4000;

/**
 * The living bot: follows the cursor, fidgets, falls asleep, and minds being poked.
 * memo keeps him from being redrawn for every few letters he types.
 */
export const Bot = memo(function Bot({ mood, talking = false, say = '', tieColor }: BotProps) {
  const root = useRef<HTMLDivElement>(null);
  const [look, setLook] = useState<Look>({ x: 0, y: 0 });
  const [act, setAct] = useState<Act | null>(null);
  const actRef = useRef<Act | null>(null);
  const endAct = useRef<number | undefined>(undefined);
  const pokes = useRef({ count: 0, last: 0 });
  const habit = useRef(0);
  const [restKey, setRestKey] = useState(0);

  const play = useCallback((next: Act, ms?: number) => {
    window.clearTimeout(endAct.current);
    actRef.current = next;
    setAct(next);
    if (ms) endAct.current = window.setTimeout(() => { actRef.current = null; setAct(null); }, ms);
  }, []);

  // A new mood from the game always wins over a poke or an idle habit.
  useEffect(() => {
    window.clearTimeout(endAct.current);
    actRef.current = null;
    setAct(null);
  }, [mood]);

  useEffect(() => () => window.clearTimeout(endAct.current), []);

  // Eyes follow the cursor. Moving also wakes him up and restarts the sleep timer.
  useEffect(() => {
    let lastRest = 0;
    const onMove = (e: PointerEvent) => {
      const box = root.current?.getBoundingClientRect();
      if (!box) return;
      const dx = e.clientX - (box.left + box.width / 2);
      const dy = e.clientY - (box.top + box.height * 0.38);
      const distance = Math.hypot(dx, dy) || 1;
      const pull = Math.min(1, distance / 160);
      const x = Math.round((dx / distance) * 13 * pull);
      const y = Math.round((dy / distance) * 10 * pull);
      setLook((old) => (old.x === x && old.y === y ? old : { x, y }));
      if (actRef.current?.mood === 'sleep') play({ mood: 'ears', quip: lines.wake }, 1700);
      if (Date.now() - lastRest > 1000) { lastRest = Date.now(); setRestKey((k) => k + 1); }
    };
    window.addEventListener('pointermove', onMove);
    return () => window.removeEventListener('pointermove', onMove);
  }, [play]);

  // Idle habits, then sleep.
  useEffect(() => {
    if (mood !== 'idle') return;
    const fidget = window.setInterval(() => {
      if (actRef.current) return;
      const next = lines.habits[habit.current++ % lines.habits.length];
      play({ mood: next.mood as Mood, quip: next.quip }, HABIT_LASTS);
    }, HABIT_EVERY);
    const nap = window.setTimeout(() => {
      window.clearInterval(fidget);
      play({ mood: 'sleep', quip: '' });
    }, SLEEP_AFTER);
    return () => { window.clearInterval(fidget); window.clearTimeout(nap); };
  }, [mood, restKey, play]);

  const poke = () => {
    if (mood === 'budged') { play({ mood: 'budged', quip: lines.pokeAfterRefund }, 1800); return; }
    const now = Date.now();
    const p = pokes.current;
    p.count = now - p.last < POKE_WINDOW ? p.count + 1 : 1;
    p.last = now;
    const step = lines.pokes[p.count - 1];
    if (p.count >= lines.pokes.length) p.count = 0;
    play({ mood: step.mood as Mood, quip: step.quip }, step.ms);
  };

  const quip = act ? act.quip : say;
  return (
    <div ref={root} className="btb-bot">
      {quip && <div className="btb-bot__quip" aria-live="polite">{quip}</div>}
      <button type="button" className="btb-bot__poke" onClick={poke} aria-label="Poke the bot">
        <BotFigure mood={act?.mood ?? mood} talking={talking && !act} look={look} tieColor={tieColor} />
      </button>
    </div>
  );
});
