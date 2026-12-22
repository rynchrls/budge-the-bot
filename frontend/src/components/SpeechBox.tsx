import { useEffect, useState } from 'react';

const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/** Types a line out. `talking` drives the bot's mouth, so sound and lips never disagree. */
export function useTypewriter(line: string, instant = false) {
  const [count, setCount] = useState(instant ? line.length : 0);
  useEffect(() => {
    if (instant || reducedMotion()) { setCount(line.length); return; }
    setCount(0);
    const timer = window.setInterval(() => {
      setCount((n) => {
        if (n + 2 >= line.length) window.clearInterval(timer);
        return Math.min(n + 2, line.length);
      });
    }, 28);
    return () => window.clearInterval(timer);
  }, [line, instant]);
  return { shown: line.slice(0, count), talking: count < line.length };
}

export function SpeechBox({ line, shown, budged = false }: { line: string; shown: string; budged?: boolean }) {
  return (
    <div className="btb-speech">
      <div className={`btb-speech__tag ${budged ? 'btb-speech__tag--budged' : ''}`}>{budged ? 'Bot, budged' : 'Bot, trainee'}</div>
      <div aria-hidden="true">{shown || '\u00a0'}</div>
      <div className="btb-sr" aria-live="polite">{line}</div>
    </div>
  );
}
