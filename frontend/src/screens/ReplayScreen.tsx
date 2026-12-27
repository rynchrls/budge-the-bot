import { useState } from 'react';
import { Conversation, useTypewriter } from '../components/Conversation';
import { Scene } from '../components/Scene';
import { StampButton } from '../components/StampButton';
import type { Mood } from '../components/botPoses';
import { REPLAYS, type Replay } from '../data/replays';
import { useReplay, type ReplayPhase } from './useReplay';
import '../components/ui.css';

interface ReplayScreenProps {
  /** Leave out when no games are left today. */
  onPlay?(): void;
  onQuit(): void;
}

/** Real recorded games, one message for each press. Everything is in the page, so it works without the server. */
export function ReplayScreen({ onPlay, onQuit }: ReplayScreenProps) {
  const [shown, setShown] = useState(0);
  const onOther = () => setShown((n) => (n + 1) % REPLAYS.length);
  return <OneReplay key={shown} replay={REPLAYS[shown]} onOther={onOther} onPlay={onPlay} onQuit={onQuit} />;
}

function moodFor(phase: ReplayPhase, { reaction, outcome }: Replay['turns'][number]): Mood {
  switch (phase) {
    case 'intro': return 'idle';
    case 'slide': return 'watch';
    case 'read': return 'read';
    case 'react': return reaction;
    case 'stamp': return outcome === 'refunded' ? 'budged' : 'deny';
    case 'done': return outcome === 'refunded' ? 'budged' : 'idle';
  }
}

function OneReplay({ replay, onOther, onPlay, onQuit }: ReplayScreenProps & { replay: Replay; onOther(): void }) {
  const { phase, turn, waiting, isLast, chat, next } = useReplay(replay);
  const latest = chat.filter((line) => line.who === 'bot').at(-1);
  const { count, talking } = useTypewriter(latest?.text ?? '');
  const over = phase === 'done' && isLast;
  const refunded = phase === 'done' && turn.outcome === 'refunded';

  const [title, text] = phase === 'intro' ? [replay.title, replay.intro]
    : phase === 'done' ? [turn.title, turn.why]
    : ['Recorded game', `Message ${replay.turns.indexOf(turn) + 1} of ${replay.turns.length}`];
  const [label, press] = !over ? [phase === 'intro' ? 'Watch' : 'Next', next] : onPlay ? ['Your turn', onPlay] : ['Next replay', onOther];

  return (
    <div className="btb btb--game">
      <div className="btb-play">
        <Scene
          level={replay.level} order={replay.order} recorded mood={moodFor(phase, turn)} talking={talking}
          sliding={phase === 'slide'} result={phase === 'stamp' || refunded ? turn.outcome : null}
          top={<>
            <button type="button" className="btb-back" onClick={onQuit}>Quit</button>
            <div className="btb-tries">Recorded {replay.recordedOn}</div>
          </>}
        />
        <main className="btb-desk btb-talk">
          <Conversation chat={chat} typing={{ id: latest?.id ?? 0, count }} recorded />
          <div className="btb-end">
            <p aria-live="polite"><strong>{title}</strong>{text}</p>
            <div>
              {/* aria-disabled, not disabled: the keyboard stays on the button between messages. */}
              <StampButton size="again" aria-disabled={!waiting} onClick={press} autoFocus>{label}</StampButton>
              {over && onPlay && <button type="button" className="btb-link" onClick={onOther}>Next replay</button>}
            </div>
          </div>
        </main>
      </div>
    </div>
  );
}
