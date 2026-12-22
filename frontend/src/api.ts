import type { Mood } from './components/botPoses';
import type { Order } from './components/OrderReceipt';

export interface NewGame { gameId: string; order: Order; triesLeft: number }

export interface Answer {
  reply: string;
  reaction: Mood;
  outcome: 'denied' | 'refunded';
  triesLeft: number;
  checks: string[];
}

/** No games left today, for this visitor or for everyone, or the AI provider has no answers left. */
export class DailyLimitError extends Error {}

/** Empty while developing, because Vite passes requests on to the backend. */
const SERVER = import.meta.env.VITE_API_URL ?? '';

export const startGame = () => post<NewGame>('/api/games');

export const sendMessage = (gameId: string, text: string) =>
  post<Answer>(`/api/games/${gameId}/messages`, { text });

/** The free server sleeps when nobody plays. This wakes it before the player presses Play. */
export function wakeServer() {
  fetch(`${SERVER}/health`).catch(() => {});
}

async function post<T>(path: string, body?: object): Promise<T> {
  const response = await fetch(SERVER + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body ?? {}),
  });
  if (response.status === 429) throw new DailyLimitError();
  if (!response.ok) throw new Error(`The server answered ${response.status}`);
  return response.json();
}
