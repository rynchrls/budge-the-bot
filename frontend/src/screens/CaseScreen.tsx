import type { FormEvent } from 'react';
import { Bot } from '../components/Bot';
import { focusOnce } from '../components/HowToPlay';
import { Office } from '../components/Office';
import { daysLate } from '../components/OrderReceipt';
import { StampButton } from '../components/StampButton';
import { TornEdge } from '../components/TornEdge';
import lines from '../data/bot-lines.json';
import type { Level } from '../data/levels';
import type { Cases } from './useCases';
import '../components/ui.css';

interface CaseScreenProps {
  level: Level;
  cases: Cases;
  picked: string | null;
  onPick(caseId: string): void;
  onNext(): void;
  onReplay(): void;
  onBack(): void;
}

/** The player chooses one late order. The first one is chosen already, so Next always works. */
export function CaseScreen({ level, cases, picked, onPick, onNext, onReplay, onBack }: CaseScreenProps) {
  const ready = cases.list.length > 0;
  // The free server sleeps when nobody plays. A replay needs no server, so it fills the wait
  const waking = !ready && !cases.failed && cases.problem !== null;
  const submit = (e: FormEvent) => { e.preventDefault(); if (ready) onNext(); };

  return (
    <div className="btb btb--setup">
      <div className="btb__room"><Office showSign={false} /></div>
      <header className="btb-top"><button type="button" className="btb-back" onClick={onBack}>Back</button></header>
      <h1 className="btb-heading" tabIndex={-1} ref={focusOnce}>Pick your case</h1>
      <div className="btb-stage">
        <div className="btb-floor">
          <div className="btb-stage__bot"><Bot tieColor={level.tie} mood={cases.problem?.mood ?? 'idle'} say={cases.problem?.line ?? lines.pickCase} /></div>
        </div>
      </div>
      <main className="btb-desk">
        <form className="btb-choose" onSubmit={submit}>
          {ready ? (
            <fieldset className="btb-cases">
              <legend className="btb-sr">Pick your case</legend>
              {cases.list.map((order) => (
                <label key={order.caseId} className="btb-case">
                  <input type="radio" name="case" value={order.caseId} checked={order.caseId === picked} onChange={() => onPick(order.caseId)} />
                  <strong>{order.item}</strong>
                  <span>{order.price}</span>
                  <span>{daysLate(order)} days late</span>
                  <TornEdge />
                </label>
              ))}
            </fieldset>
          ) : (
            <p className="btb-cases__waiting" role="status">{cases.failed ? 'The cases did not load.' : waking ? 'The office is opening. This can take a minute.' : 'Getting the cases...'}</p>
          )}
          {cases.failed && !ready ? <StampButton size="send" onClick={cases.reload}>Try again</StampButton>
            : waking ? <StampButton size="send" onClick={onReplay}>Watch a replay</StampButton>
            : <StampButton size="send" type="submit" disabled={!ready}>Next</StampButton>}
        </form>
      </main>
    </div>
  );
}
