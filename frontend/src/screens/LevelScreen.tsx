import type { FormEvent } from 'react';
import { Bot } from '../components/Bot';
import { focusOnce } from '../components/HowToPlay';
import { Office } from '../components/Office';
import { StampButton } from '../components/StampButton';
import { LEVELS, type Level } from '../data/levels';
import '../components/ui.css';

interface LevelScreenProps {
  picked: Level;
  onPick(level: Level): void;
  onNext(): void;
  onQuit(): void;
}

/** The player chooses which bot to face. All three are open, and the bot on screen changes with the choice. */
export function LevelScreen({ picked, onPick, onNext, onQuit }: LevelScreenProps) {
  const submit = (e: FormEvent) => { e.preventDefault(); onNext(); };

  return (
    <div className="btb btb--setup">
      <div className="btb__room"><Office showSign={false} /></div>
      <header className="btb-top"><button type="button" className="btb-back" onClick={onQuit}>Quit</button></header>
      <h1 className="btb-heading" tabIndex={-1} ref={focusOnce}>Pick your bot</h1>
      <div className="btb-stage">
        <div className="btb-floor">
          <div className="btb-stage__bot"><Bot mood="idle" tieColor={picked.tie} say={picked.line} /></div>
        </div>
      </div>
      <main className="btb-desk">
        <form className="btb-choose" onSubmit={submit}>
          <fieldset className="btb-levels">
            <legend className="btb-sr">Pick your bot</legend>
            {LEVELS.map((level) => (
              <label key={level.id} className="btb-level">
                <Tie color={level.tie} />
                <strong>{level.name}</strong>
                <input type="radio" name="level" value={level.id} checked={level.id === picked.id} onChange={() => onPick(level)} />
                <span>{level.does}</span>
              </label>
            ))}
          </fieldset>
          <StampButton size="send" type="submit">Next</StampButton>
        </form>
      </main>
    </div>
  );
}

function Tie({ color }: { color: string }) {
  return (
    <svg aria-hidden="true" viewBox="150 232 60 112">
      <path d="M166 240H194L188 260L204 318L180 340L156 318L172 260Z" fill={color} stroke="#1B1B3A" strokeWidth="8" strokeLinejoin="round" />
    </svg>
  );
}
