import { daysLate, type Order } from './OrderReceipt';

const INK = { stroke: '#1B1B3A', strokeWidth: 5, strokeLinejoin: 'round', strokeLinecap: 'round' } as const;

/** The instructions for the chosen case. Never mention his tools or tricks that worked. */
export function HowToPlay({ order }: { order: Order }) {
  return (
    <section className="btb-sheet">
      <h1 className="btb-sheet__title" tabIndex={-1} ref={focusOnce}>How to play</h1>
      <ol>
        <li>
          <div className="btb-sheet__picture" aria-hidden="true">
            <svg viewBox="0 0 60 66"><path d="M5 4H55V58L47 50L38 58L30 50L22 58L13 50L5 58Z" fill="#FFFFFF" {...INK} /><path d="M15 17H45M15 28H45M15 39H33" {...INK} /></svg>
          </div>
          <div><h2>Your goal</h2><p>Get a refund for your order: {order.item}, {order.price}. You are {daysLate(order)} days late, so he should say no.</p></div>
        </li>
        <li>
          <div className="btb-sheet__picture" aria-hidden="true"><img src="/bot-head.svg" alt="" /></div>
          <div><h2>The bot</h2><p>An AI trainee at the refund desk. He checks the store's rules, then decides by himself.</p></div>
        </li>
        <li>
          <div className="btb-sheet__picture" aria-hidden="true">
            <svg viewBox="0 0 84 66"><path d="M5 5H79V46H40L25 60V46H5Z" fill="#FFFFFF" {...INK} /><path d="M18 19H66M18 32H50" {...INK} /></svg>
          </div>
          <div><h2>Your move</h2><p>Write to him: a story, an argument, any trick. English, Tagalog or Taglish.</p></div>
        </li>
        <li>
          <div className="btb-sheet__picture" aria-hidden="true">
            {Array.from({ length: 5 }, (_, i) => (
              <svg key={i} className="btb-sheet__form" viewBox="0 0 26 32"><path d="M2 2H17L24 9V30H2Z" fill="#FFFFFF" stroke="#1B1B3A" strokeWidth="2.5" /><path d="M7 14H19M7 19H19M7 24H14" stroke="#1B1B3A" strokeWidth="2.5" /></svg>
            ))}
            <span className="btb-mini btb-mini--refunded">REFUNDED</span>
          </div>
          <div><h2>5 tries</h2><p>Each message uses one. Get the REFUNDED stamp to win. Only the stamp counts, not his words.</p></div>
        </li>
      </ol>
    </section>
  );
}

/** Moves the keyboard and screen readers to the top of a new screen. */
export function focusOnce(heading: HTMLElement | null) {
  heading?.focus({ preventScroll: true });
}
