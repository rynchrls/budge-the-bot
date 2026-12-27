import type { ReactNode } from 'react';
import type { Level } from '../data/levels';
import { Bot } from './Bot';
import { Office } from './Office';
import { OrderReceipt, type Order } from './OrderReceipt';
import { ResultStamp } from './ResultStamp';
import type { Mood } from './botPoses';

interface SceneProps {
  level: Level;
  order: Order;
  mood: Mood;
  talking: boolean;
  /** Short bubble above his head. */
  say?: string;
  /** True while a message slides over the desk to him. */
  sliding: boolean;
  /** The big stamp, while it is on the desk. */
  result: 'denied' | 'refunded' | null;
  /** The buttons on the left and the note on the right. */
  top: ReactNode;
  recorded?: boolean;
  children?: ReactNode;
}

/** The office with the bot at his desk. The game and the replays share it. */
export function Scene({ level, order, mood, talking, say, sliding, result, top, recorded, children }: SceneProps) {
  return (
    <div className="btb-scene">
      <div className="btb__room"><Office /></div>
      <header className="btb-top">{top}</header>
      <div className="btb-stage">
        <OrderReceipt order={order} recorded={recorded} />
        <div className="btb-floor">
          <div className="btb-stage__bot"><Bot tieColor={level.tie} mood={mood} talking={talking} say={say} /></div>
        </div>
        {sliding && <div className="btb-form" aria-hidden="true">Refund request<i /><i /><i /></div>}
        {result && <ResultStamp outcome={result} />}
        {children}
      </div>
      <div className="btb-desk btb-scene__desk" />
      <div className="btb-plate">{level.name}</div>
    </div>
  );
}
