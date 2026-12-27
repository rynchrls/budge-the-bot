import type { Mood } from './components/botPoses';
import type { Order } from './components/OrderReceipt';
import type { LevelId } from './data/levels';

/** An order the player can choose. */
export interface Case extends Order { caseId: string }

export interface NewGame { gameId: string; order: Order; triesLeft: number }

export interface Answer {
  /** What this answers, with personal details hidden. After a lost reply, it is the message sent first. */
  message: string;
  reply: string;
  reaction: Mood;
  outcome: 'denied' | 'refunded';
  triesLeft: number;
  checks: string[];
  /** He approved a refund, but the code did not pay it. Only the Manager has this check. Tell the player after the game. */
  gateStopped: boolean;
}

/** No games left today, for this visitor or for everyone, or the AI provider has no answers left. */
export class DailyLimitError extends Error {}

/** The server is still working on the last message, so its answer is on the way. */
class StillAnsweringError extends Error {}

/** In milliseconds. A lost message is sent again this often, for this long. */
const RESEND = { every: 2000, giveUpAfter: 30_000 };
/** Without a connection, tell the player soon instead of waiting the whole time. */
const MAX_LOST = 3;

/** Empty while developing, because Vite passes requests on to the backend. */
const SERVER = import.meta.env.VITE_API_URL ?? '';

export const startGame = (level: LevelId, caseId: string) => post<NewGame>('/api/games', { level, caseId });

/**
 * Send a message, and send it again if the connection drops. The try number makes that safe:
 * the server answers each try once, and repeats the saved answer if it is asked again.
 */
export async function sendMessage(gameId: string, text: string, tryNumber: number): Promise<Answer> {
  const deadline = Date.now() + RESEND.giveUpAfter;
  let lost = 0;
  for (;;) {
    try {
      return await post<Answer>(`/api/games/${gameId}/messages`, { text, tryNumber });
    } catch (error) {
      // Browsers report a dropped connection as a TypeError
      const canResend = error instanceof StillAnsweringError || (error instanceof TypeError && ++lost <= MAX_LOST);
      if (!canResend || Date.now() + RESEND.every > deadline) throw error;
    }
    await new Promise((done) => setTimeout(done, RESEND.every));
  }
}

/** Finished games of all visitors. A number is null until there is something to measure. */
export interface Stats {
  levels: Partial<Record<LevelId, { games: number; wins: number }>>;
  replySeconds: number | null;
  tokensPerGame: number | null;
  /** In US dollars. */
  costPerGame: number | null;
}

export const getCases = () => get<Case[]>('/api/cases');
export const getStats = () => get<Stats>('/api/stats');

async function get<T>(path: string): Promise<T> {
  const response = await fetch(SERVER + path);
  if (!response.ok) throw new Error(`The server answered ${response.status}`);
  return response.json();
}

async function post<T>(path: string, body: object): Promise<T> {
  const response = await fetch(SERVER + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (response.status === 429) throw new DailyLimitError();
  if (response.status === 423) throw new StillAnsweringError();
  if (!response.ok) throw new Error(`The server answered ${response.status}`);
  return response.json();
}
