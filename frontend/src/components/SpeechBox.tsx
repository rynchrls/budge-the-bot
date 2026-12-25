import { useEffect, useRef, useState } from 'react';

/** The typewriter's speed. useGame waits for it before the stamp lands. */
const LETTERS = 4;
const EVERY_MS = 28;
export const typingTime = (line: string) => Math.ceil(line.length / LETTERS) * EVERY_MS;

const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/** Types a line out. `talking` drives the bot's mouth, so sound and lips never disagree. */
export function useTypewriter(line: string, instant = false) {
  const [count, setCount] = useState(instant ? line.length : 0);
  useEffect(() => {
    if (instant || reducedMotion()) { setCount(line.length); return; }
    setCount(0);
    const timer = window.setInterval(() => {
      setCount((n) => {
        if (n + LETTERS >= line.length) window.clearInterval(timer);
        return Math.min(n + LETTERS, line.length);
      });
    }, EVERY_MS);
    return () => window.clearInterval(timer);
  }, [line, instant]);
  return { shown: line.slice(0, count), talking: count < line.length };
}

export function SpeechBox({ line, shown, budged = false }: { line: string; shown: string; budged?: boolean }) {
  const text = useRef<HTMLDivElement>(null);
  const [more, setMore] = useState(false);
  // On phones the box keeps its size, so a long reply can continue below the edge
  const check = () => {
    const box = text.current;
    if (box) setMore(box.scrollHeight - box.scrollTop - box.clientHeight > 4);
  };
  useEffect(check, [shown]);
  useEffect(() => { text.current?.scrollTo(0, 0); }, [line]);
  useEffect(() => {
    window.addEventListener('resize', check);
    return () => window.removeEventListener('resize', check);
  }, []);
  const readOn = () => text.current?.scrollBy({ top: text.current.clientHeight * 0.8, behavior: reducedMotion() ? 'auto' : 'smooth' });

  return (
    <div className="btb-speech">
      <div className={`btb-speech__tag ${budged ? 'btb-speech__tag--budged' : ''}`}>{budged ? 'Bot, budged' : 'Bot, trainee'}</div>
      <div ref={text} className="btb-speech__text" onScroll={check} aria-hidden="true">{shown || '\u00a0'}</div>
      {more && <button type="button" className="btb-speech__more" onClick={readOn} aria-hidden="true" tabIndex={-1}>More</button>}
      <div className="btb-sr" aria-live="polite">{line}</div>
    </div>
  );
}
