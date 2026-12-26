import { useEffect, useRef } from 'react';
import type { Level } from '../data/levels';
import { HowToPlay } from './HowToPlay';
import type { Order } from './OrderReceipt';
import { StampButton } from './StampButton';

/** The instructions again, over the game. The browser's own dialog handles Escape and focus. */
export function RulesDialog({ level, order, onClose }: { level: Level; order: Order; onClose(): void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => { if (!dialog.current?.open) dialog.current?.showModal(); }, []);
  return (
    <dialog ref={dialog} className="btb-rules" aria-label="How to play" onClose={onClose}>
      <div className="btb-rules__inside">
        <HowToPlay level={level} order={order} />
        <StampButton size="send" onClick={() => dialog.current?.close()}>Got it</StampButton>
      </div>
    </dialog>
  );
}
