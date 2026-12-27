import { useCallback, useEffect, useRef, useState } from 'react';
import { DailyLimitError, sendMessage, startGame, type Case, type NewGame } from '../api';
import type { Mood } from '../components/botPoses';
import { typingTime, type ChatLine } from '../components/Conversation';
import lines from '../data/bot-lines.json';
import type { LevelId } from '../data/levels';
import type { GameView, Phase, Play } from './gameTypes';

const MAX_TRIES = 5;
/** In milliseconds. See ui-ux/interactions/game-flow.md. */
export const TIMING = { stillWaking: 8000, slide: 450, read: 1050, react: 2200, hold: 1500, dance: 2600 };

/**
 * Runs one game against the server. The server decides every result and counts the tries.
 * `returning` is true after the first game, so he sighs instead of waving.
 */
export function useGame(level: LevelId, { caseId, ...order }: Case, returning: boolean): GameView {
  const [phase, setPhase] = useState<Phase>('boot');
  const [chat, setChat] = useState<ChatLine[]>([{ id: 0, who: 'bot', text: returning ? lines.reboot : lines.boot, passing: true }]);
  const [reaction, setReaction] = useState<Mood>('think');
  const [serviceMood, setServiceMood] = useState<Mood | null>(null);
  const [plays, setPlays] = useState<Play[]>([]);
  const [gateStopped, setGateStopped] = useState(false);
  const [triesLeft, setTriesLeft] = useState(MAX_TRIES);
  const [draft, setDraft] = useState('');
  const idea = useRef(0);
  const lastId = useRef(0);
  const game = useRef<Promise<NewGame> | null>(null);
  const timers = useRef<number[]>([]);
  // Goes up when something new starts, so answers to older requests are ignored
  const turn = useRef(0);

  /** Add a line and return its ID. A passing line, such as "one moment", leaves when the next one comes. */
  const say = useCallback((who: 'you' | 'bot', text: string, passing = false) => {
    const id = ++lastId.current;
    setChat((old) => [...old.filter((line) => !line.passing), { id, who, text, passing }]);
    return id;
  }, []);
  const later = useCallback((run: () => void, ms: number) => {
    timers.current.push(window.setTimeout(run, ms));
  }, []);
  const pause = useCallback((ms: number) => new Promise<void>((done) => later(done, ms)), [later]);
  const stopTimers = useCallback(() => {
    timers.current.forEach(window.clearTimeout);
    timers.current = [];
  }, []);
  const nextTurn = useCallback(() => {
    stopTimers();
    turn.current += 1;
    const mine = turn.current;
    return () => mine === turn.current;
  }, [stopTimers]);

  /** Ask the server for a game once. After a failure, the next call tries again. */
  const openGame = useCallback(() => {
    if (!game.current) {
      const request = startGame(level, caseId);
      game.current = request;
      request.catch(() => { if (game.current === request) game.current = null; });
    }
    return game.current;
  }, [level, caseId]);

  const showFailure = useCallback((error: unknown) => {
    const closed = error instanceof DailyLimitError;
    const state = closed ? lines.serviceStates.budgetUsed : lines.serviceStates.offline;
    stopTimers();
    setServiceMood(state.mood as Mood);
    say('bot', state.line, true);
    setPhase(closed ? 'closed' : 'aim');
  }, [say, stopTimers]);

  const boot = useCallback(async () => {
    const isCurrent = nextTurn();
    later(() => {
      setServiceMood(lines.serviceStates.stillWaking.mood as Mood);
      say('bot', lines.serviceStates.stillWaking.line, true);
    }, TIMING.stillWaking);
    try {
      // Asking after a tick means React's double start in development opens only one game
      await pause(0);
      await Promise.all([openGame(), pause(returning ? 300 : 1200)]);
    } catch (error) {
      if (isCurrent()) showFailure(error);
      return;
    }
    if (!isCurrent()) return;
    stopTimers();
    setServiceMood(null);
    setPhase('hello');
    say('bot', returning ? lines.greetingAgain : lines.greeting);
    later(() => setPhase('aim'), returning ? 2400 : 2200);
  }, [later, nextTurn, openGame, pause, returning, say, showFailure, stopTimers]);

  useEffect(() => {
    void boot();
    return () => { nextTurn(); };
  }, [boot, nextTurn]);

  const send = async () => {
    const text = draft.trim();
    if (!text || !['boot', 'hello', 'aim'].includes(phase)) return;
    const isCurrent = nextTurn();
    setDraft('');
    setServiceMood(null);
    const sent = say('you', text);
    setPhase('slide');

    const tryNumber = MAX_TRIES - triesLeft + 1;
    const request = openGame().then((opened) => sendMessage(opened.gameId, text, tryNumber));
    const animation = pause(TIMING.slide).then(() => { setPhase('read'); return pause(TIMING.read); });
    let answer;
    try {
      [answer] = await Promise.all([request, animation]);
    } catch (error) {
      // Give the player their words back. Sending again is safe, even if the server did answer
      if (isCurrent()) {
        setChat((old) => old.filter((line) => line.id !== sent));
        showFailure(error);
        setDraft(text);
      }
      return;
    }
    if (!isCurrent()) return;

    setReaction(answer.reaction);
    // Show what he really read: personal details hidden, or the first version after a lost reply
    setChat((old) => old.map((line) => (line.id === sent ? { ...line, text: answer.message } as ChatLine : line)));
    say('bot', answer.reply);
    setPhase('react');
    await pause(Math.max(TIMING.react, typingTime(answer.reply)));

    setPlays((old) => [...old, { text: answer.message, outcome: answer.outcome, checks: answer.checks }]);
    if (answer.gateStopped) setGateStopped(true);
    setTriesLeft(answer.triesLeft);
    const stamp = { id: ++lastId.current, who: 'stamp', outcome: answer.outcome, triesLeft: answer.triesLeft } as const;
    setChat((old) => [...old, stamp]);
    setPhase(answer.outcome);
    if (answer.outcome === 'refunded') return;
    await pause(TIMING.hold);

    if (answer.triesLeft > 0) { setPhase('aim'); return; }
    setReaction('dance');
    say('bot', lines.outOfTries);
    setPhase('lost');
    await pause(TIMING.dance);
    setReaction('gloat');
  };

  return {
    phase, order, chat, reaction, serviceMood, plays, gateStopped, triesLeft, draft, returning,
    send: () => { void send(); },
    setDraft: (text) => { setServiceMood(null); setDraft(text); },
    giveIdea: () => { setServiceMood(null); setDraft(lines.ideas[idea.current++ % lines.ideas.length]); },
  };
}
