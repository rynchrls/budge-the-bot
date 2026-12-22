import type { Mood } from '../components/botPoses';
import type { Order } from '../components/OrderReceipt';

/** The order every turn follows. See interactions/game-flow.md for timings. */
export type Phase =
  | 'boot' | 'hello'            // he wakes up and greets
  | 'aim'                       // the player's turn
  | 'slide' | 'read' | 'react'  // his turn
  | 'denied' | 'refunded'       // the stamp
  | 'lost'                      // five denials
  | 'closed';                   // the daily limit is used up

export interface Play { text: string; outcome: 'denied' | 'refunded'; checks: string[] }

export interface GameView {
  phase: Phase;
  /** Empty until the server has opened the game. */
  order: Order | null;
  line: string;
  /** Pose used while phase is 'react'. Comes from the server's answer. */
  reaction: Mood;
  /** Pose while the server is waking or cannot be reached. It replaces the usual one. */
  serviceMood: Mood | null;
  plays: Play[];
  /** Counted by the server. */
  triesLeft: number;
  draft: string;
  /** True after "Try again", so he sighs instead of waving. */
  returning: boolean;
  setDraft(text: string): void;
  send(): void;
  giveIdea(): void;
  restart(): void;
}
