export interface Order { item: string; price: string; limitDays: number; daysSinceDelivery: number }

/** The player's order as a torn receipt. Keep it to one short sentence. Phones get a shorter one. */
export function OrderReceipt({ order }: { order: Order }) {
  return (
    <div className="btb-receipt">
      <span className="btb-wide">
        <strong>Your late return</strong>
        {order.item}, {order.price}. The limit is {order.limitDays} days. You are at {order.daysSinceDelivery}.
      </span>
      <span className="btb-narrow">{order.item}, {order.price}. Day {order.daysSinceDelivery} of {order.limitDays}.</span>
      <svg viewBox="0 0 236 16" preserveAspectRatio="none" aria-hidden="true">
        <path d="M2 0L14 12L30 1L46 12L62 1L78 12L94 1L110 12L126 1L142 12L158 1L174 12L190 1L206 12L222 1L234 12V0" fill="#FFFFFF" stroke="#1B1B3A" strokeWidth="4" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
        <path d="M4 0H232" stroke="#FFFFFF" strokeWidth="6" />
      </svg>
    </div>
  );
}
