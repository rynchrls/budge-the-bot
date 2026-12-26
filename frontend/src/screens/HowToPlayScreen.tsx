import { Bot } from '../components/Bot';
import { HowToPlay } from '../components/HowToPlay';
import { Office } from '../components/Office';
import type { Order } from '../components/OrderReceipt';
import { StampButton } from '../components/StampButton';
import lines from '../data/bot-lines.json';
import '../components/ui.css';

/** Shown before the first game of a visit. During a game, the Rules button shows the same sheet. */
export function HowToPlayScreen({ order, onStart, onBack }: { order: Order; onStart(): void; onBack(): void }) {
  return (
    <div className="btb btb--setup">
      <div className="btb__room"><Office showSign={false} /></div>
      <header className="btb-top"><button type="button" className="btb-back" onClick={onBack}>Back</button></header>
      <div className="btb-stage">
        <div className="btb-floor">
          <div className="btb-stage__bot"><Bot mood="wave" say={lines.howToPlay} /></div>
        </div>
      </div>
      <main className="btb-desk">
        <div className="btb-choose">
          <HowToPlay order={order} />
          <StampButton size="send" onClick={onStart}>Start</StampButton>
        </div>
      </main>
    </div>
  );
}
