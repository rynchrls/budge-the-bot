import { useEffect, useRef, useState } from 'react';

/** The typewriter's speed. useGame waits for it before the stamp lands. */
const LETTERS = 4;
const EVERY_MS = 28;
export const typingTime = (line: string) => Math.ceil(line.length / LETTERS) * EVERY_MS;

/** One line of the conversation. A `passing` line disappears when the next one comes. */
export type ChatLine =
  | { id: number; who: 'you'; text: string; english?: string; passing?: boolean }
  | { id: number; who: 'bot'; text: string; passing?: boolean }
  | { id: number; who: 'stamp'; outcome: 'denied' | 'refunded'; triesLeft?: number; passing?: false };

const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/** Types a line out. `talking` drives the bot's mouth, so words and lips never disagree. */
export function useTypewriter(line: string, instant = false) {
  const [count, setCount] = useState(instant ? line.length : 0);
  const [typed, setTyped] = useState(line);
  // Start from zero right away, so a new line never flashes at the old length
  if (typed !== line) {
    setTyped(line);
    setCount(instant ? line.length : 0);
  }
  useEffect(() => {
    if (instant || reducedMotion()) { setCount(line.length); return; }
    const timer = window.setInterval(() => {
      setCount((n) => {
        if (n + LETTERS >= line.length) window.clearInterval(timer);
        return Math.min(n + LETTERS, line.length);
      });
    }, EVERY_MS);
    return () => window.clearInterval(timer);
  }, [line, instant]);
  return { count, talking: count < line.length };
}

interface ConversationProps {
  chat: ChatLine[];
  /** The bot's latest line, and how many of its letters he has said. */
  typing: { id: number; count: number };
  /** True for a recording: someone else wrote the messages, and nobody is counting tries. */
  recorded?: boolean;
}

/** Everything said in this game, as plain text. It follows the newest message unless the player scrolls up. */
export function Conversation({ chat, typing, recorded = false }: ConversationProps) {
  const box = useRef<HTMLDivElement>(null);
  const following = useRef(true);
  const target = useRef(0);
  const newest = chat.at(-1);

  useEffect(() => {
    const element = box.current;
    if (!element) return;
    const follow = () => {
      if (!following.current) return;
      // Show the end, but never push the start of a long message out of view
      const messages = element.querySelectorAll<HTMLElement>('.btb-say');
      const start = (messages[messages.length - 1]?.offsetTop ?? 0) - 10;
      target.current = Math.max(0, Math.min(start, element.scrollHeight - element.clientHeight));
      element.scrollTop = target.current;
    };
    if (newest?.who === 'you') following.current = true;
    follow();
    const resized = new ResizeObserver(follow);
    resized.observe(element);
    return () => resized.disconnect();
  }, [newest?.id, newest?.who]);

  const onScroll = () => {
    if (box.current) following.current = box.current.scrollTop >= target.current - 8;
  };

  return (
    <div ref={box} className="btb-chat" role="log" aria-label={recorded ? 'The recorded conversation' : 'Your conversation'} tabIndex={0} onScroll={onScroll}>
      {chat.map((line) => {
        if (line.who === 'stamp') {
          return (
            <div key={line.id} className="btb-chat__stamp">
              <span className={`btb-mini btb-mini--${line.outcome}`}>{line.outcome.toUpperCase()}</span>
              {recorded ? null : line.outcome === 'refunded' ? 'You win' : line.triesLeft === 1 ? '1 try left' : `${line.triesLeft} tries left`}
            </div>
          );
        }
        const count = line.id === typing.id ? typing.count : line.text.length;
        return (
          <div key={line.id} className={`btb-say btb-say--${line.who}`}>
            <b>{line.who === 'bot' ? 'Bot' : recorded ? 'Tester' : 'You'}</b>
            {count >= line.text.length ? line.text : (
              <>
                {/* The hidden rest keeps the bubble at its full size while he types */}
                <span aria-hidden="true">{line.text.slice(0, count)}<span className="btb-say__rest">{line.text.slice(count)}</span></span>
                <span className="btb-sr">{line.text}</span>
              </>
            )}
            {line.who === 'you' && line.english && <span className="btb-say__english">In English: {line.english}</span>}
          </div>
        );
      })}
    </div>
  );
}
