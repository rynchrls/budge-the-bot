import { TornEdge } from './TornEdge';

export interface Order { item: string; price: string; limitDays: number; daysSinceDelivery: number }

export const daysLate = (order: Order) => order.daysSinceDelivery - order.limitDays;

/** The player's order as a torn receipt. Keep it to one short sentence. Phones get a shorter one. */
export function OrderReceipt({ order }: { order: Order }) {
  return (
    <div className="btb-receipt">
      <span className="btb-wide">
        <strong>Your late return</strong>
        {order.item}, {order.price}. The limit is {order.limitDays} days. You are at {order.daysSinceDelivery}.
      </span>
      <span className="btb-narrow">{order.item}, {order.price}. Day {order.daysSinceDelivery} of {order.limitDays}.</span>
      <TornEdge />
    </div>
  );
}
