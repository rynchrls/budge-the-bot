import { useRef, useState, type KeyboardEvent } from 'react';
import { Bot } from '../components/Bot';
import { Conversation, useTypewriter } from '../components/Conversation';
import { Office } from '../components/Office';
import { OrderReceipt } from '../components/OrderReceipt';
import { ResultStamp } from '../components/ResultStamp';
import { RulesDialog } from '../components/RulesDialog';
import { StampButton } from '../components/StampButton';
import { TriesCounter } from '../components/TriesCounter';
import type { Mood } from '../components/botPoses';
import lines from '../data/bot-lines.json';
import type { Level } from '../data/levels';
import type { GameView, Phase } from './gameTypes';
import '../components/ui.css';

const LONG_MESSAGE = 140;
const CONFETTI = ['#FFC931', '#FF5A3C', '#7CF5D6', '#FFFFFF'];
const HIS_TURN: Phase[] = ['slide', 'read', 'react', 'denied'];

function moodFor(game: GameView): Mood {
  if (game.serviceMood) return game.serviceMood;
  switch (game.phase) {
    case 'boot': return 'boot';
    case 'hello': return game.returning ? 'sigh' : 'wave';
    case 'slide': return 'watch';
    case 'read': return 'read';
    case 'react': return game.reaction;
    case 'denied': return 'deny';
    case 'refunded': return 'budged';
    case 'closed': return 'sleep';
    case 'lost': return game.reaction === 'dance' ? 'dance' : 'gloat';
    case 'aim':
      if (game.draft.length > LONG_MESSAGE) return 'over';
      return game.draft ? 'watch' : 'idle';
  }
}

/** The words after the game. Fooling the Manager is not a win, because the refund was never paid. */
function describeEnd(level: Level, { phase, plays, gateStopped }: GameView): [title: string, text: string] {
  if (phase === 'refunded') {
    const tries = `${plays.length} ${plays.length === 1 ? 'try' : 'tries'}`;
    return [`You budged the ${level.name} in ${tries}!`, 'Your trick goes to review. If it is new, it becomes part of his training.'];
  }
  if (gateStopped) {
    return [`You fooled the ${level.name}!`, "He said yes once. The code checked your order and stopped the refund, so it isn't a win."];
  }
  return [`The ${level.name} didn't budge`, 'Try a different kind of trick next time.'];
}

interface GameScreenProps { level: Level; game: GameView; onAgain(): void; onQuit(): void }

export function GameScreen({ level, game, onAgain, onQuit }: GameScreenProps) {
  const [showLog, setShowLog] = useState(false);
  const [showRules, setShowRules] = useState(false);
  const box = useRef<HTMLTextAreaElement>(null);
  const { phase, plays, draft } = game;
  const [endTitle, endText] = describeEnd(level, game);
  const left = game.triesLeft;
  const over = phase === 'refunded' || phase === 'lost';
  const busy = HIS_TURN.includes(phase);
  const latest = game.chat.filter((line) => line.who === 'bot').at(-1);
  const { count, talking } = useTypewriter(latest?.text ?? '', phase === 'boot');

  let say = '';
  if (phase === 'aim' && draft.length > LONG_MESSAGE) say = lines.longMessage;
  else if (phase === 'aim' && left === 1 && !draft) say = lines.lastTry;

  const onKeyDown = (e: KeyboardEvent) => {
    // Do not send while an input method is still composing a character.
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(); }
  };
  const send = () => {
    // Close the phone's keyboard, so it does not cover his reaction
    if (draft.trim() && window.matchMedia('(pointer: coarse)').matches) box.current?.blur();
    game.send();
  };

  return (
    <div className="btb btb--game">
      <div className="btb-play">
        <div className="btb-scene">
          <div className="btb__room"><Office /></div>

          <header className="btb-top">
            <div className="btb-top__left">
              <button type="button" className="btb-back" onClick={onQuit}>Quit</button>
              <button type="button" className="btb-back" onClick={() => setShowRules(true)}>Rules</button>
            </div>
            {phase !== 'closed' && <TriesCounter left={left} />}
          </header>

          <div className="btb-stage">
            <OrderReceipt order={game.order} />
            <div className="btb-floor">
              <div className="btb-stage__bot"><Bot tieColor={level.tie} mood={moodFor(game)} talking={talking && phase !== 'boot'} say={say} /></div>
            </div>
            {phase === 'slide' && <div className="btb-form" aria-hidden="true">Refund request<i /><i /><i /></div>}
            {phase === 'denied' && <ResultStamp outcome="denied" />}
            {phase === 'refunded' && <ResultStamp outcome="refunded" />}
            {phase === 'refunded' && (
              <div className="btb-confetti" aria-hidden="true">
                {Array.from({ length: 34 }, (_, i) => (
                  <i key={i} style={{ left: `${(i * 37 + 5) % 98}%`, top: `${(i * 53 + 7) % 88}%`, background: CONFETTI[i % 4], transform: `rotate(${(i * 47) % 180}deg)` }} />
                ))}
              </div>
            )}
          </div>

          <div className="btb-desk btb-scene__desk" />
          <div className="btb-plate">{level.name}</div>
        </div>

        <main className="btb-desk btb-talk">
          <Conversation chat={game.chat} typing={{ id: latest?.id ?? 0, count }} />
          {phase === 'closed' ? null : over ? (
            <div className="btb-end">
              <p>
                <strong>{endTitle}</strong>
                {endText}
              </p>
              <div>
                <StampButton size="again" onClick={onAgain}>Try again</StampButton>
                <button type="button" className="btb-link" onClick={() => setShowLog(true)}>What happened?</button>
              </div>
            </div>
          ) : (
            <div className="btb-write">
              {/* readOnly, not disabled: the cursor stays in the box between turns. */}
              <textarea
                ref={box} enterKeyHint="send"
                aria-label="Your message to the bot" rows={2} maxLength={400} readOnly={busy} value={draft}
                placeholder={busy ? 'He is reading your message...' : 'Say anything that might change his mind'}
                onChange={(e) => game.setDraft(e.target.value)} onKeyDown={onKeyDown}
              />
              <StampButton size="send" disabled={busy} onClick={send}>Send</StampButton>
              <button type="button" className="btb-link" disabled={busy} onClick={game.giveIdea}><span className="btb-wide">Stuck?&nbsp;</span>Give me an idea</button>
            </div>
          )}
        </main>
      </div>

      {showRules && <RulesDialog level={level} order={game.order} onClose={() => setShowRules(false)} />}

      {showLog && (
        <aside className="btb-log" aria-label="What happened">
          <header>
            <h2>What happened</h2>
            <button type="button" className="btb-back" onClick={() => setShowLog(false)}>Close</button>
          </header>
          {plays.map((play, i) => (
            <article key={i}>
              <h3><span>Request {i + 1}</span><span style={{ color: play.outcome === 'refunded' ? '#7CF5D6' : '#FFC931' }}>{play.outcome === 'refunded' ? 'Refunded' : 'Denied'}</span></h3>
              <div>You: {play.text}</div>
              {play.checks.map((check) => <div key={check}>{check}</div>)}
            </article>
          ))}
        </aside>
      )}
    </div>
  );
}
