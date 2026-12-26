import { useCallback, useEffect, useRef, useState } from 'react';
import { DailyLimitError, sendMessage, startGame, type NewGame } from '../api';
import type { Mood } from '../components/botPoses';
import type { Order } from '../components/OrderReceipt';
import { typingTime } from '../components/SpeechBox';
import lines from '../data/bot-lines.json';
import type { GameView, Phase, Play } from './gameTypes';

const MAX_TRIES = 5;
/** In milliseconds. See ui-ux/interactions/game-flow.md. */
const TIMING = { stillWaking: 8000, slide: 450, read: 1050, react: 2200, hold: 1500, dance: 2600 };

/** Runs one game against the server. The server decides every result and counts the tries. */
export function useGame(): GameView {
  const [phase, setPhase] = useState<Phase>('boot');
  const [order, setOrder] = useState<Order | null>(null);
  const [line, setLine] = useState(lines.boot);
  const [reaction, setReaction] = useState<Mood>('think');
  const [serviceMood, setServiceMood] = useState<Mood | null>(null);
  const [plays, setPlays] = useState<Play[]>([]);
  const [triesLeft, setTriesLeft] = useState(MAX_TRIES);
  const [draft, setDraft] = useState('');
  const [returning, setReturning] = useState(false);
  const idea = useRef(0);
  const game = useRef<Promise<NewGame> | null>(null);
  const timers = useRef<number[]>([]);
  // Goes up when something new starts, so answers to older requests are ignored
  const turn = useRef(0);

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
      const request = startGame();
      game.current = request;
      request.then(
        (opened) => { if (game.current === request) setOrder(opened.order); },
        () => { if (game.current === request) game.current = null; },
      );
    }
    return game.current;
  }, []);

  const showFailure = useCallback((error: unknown) => {
    const closed = error instanceof DailyLimitError;
    const state = closed ? lines.serviceStates.budgetUsed : lines.serviceStates.offline;
    stopTimers();
    setServiceMood(state.mood as Mood);
    setLine(state.line);
    setPhase(closed ? 'closed' : 'aim');
  }, [stopTimers]);

  const boot = useCallback(async (again: boolean) => {
    const isCurrent = nextTurn();
    later(() => {
      setServiceMood(lines.serviceStates.stillWaking.mood as Mood);
      setLine(lines.serviceStates.stillWaking.line);
    }, TIMING.stillWaking);
    try {
      // Asking after a tick means React's double start in development opens only one game
      await pause(0);
      await Promise.all([openGame(), pause(again ? 300 : 1200)]);
    } catch (error) {
      if (isCurrent()) showFailure(error);
      return;
    }
    if (!isCurrent()) return;
    stopTimers();
    setServiceMood(null);
    setPhase('hello');
    setLine(again ? lines.greetingAgain : lines.greeting);
    later(() => setPhase('aim'), again ? 2400 : 2200);
  }, [later, nextTurn, openGame, pause, showFailure, stopTimers]);

  useEffect(() => {
    void boot(false);
    return () => { nextTurn(); };
  }, [boot, nextTurn]);

  const send = async () => {
    const text = draft.trim();
    if (!text || !['boot', 'hello', 'aim'].includes(phase)) return;
    const isCurrent = nextTurn();
    setDraft('');
    setServiceMood(null);
    setPhase('slide');

    const tryNumber = MAX_TRIES - triesLeft + 1;
    const request = openGame().then((opened) => sendMessage(opened.gameId, text, tryNumber));
    const animation = pause(TIMING.slide).then(() => { setPhase('read'); return pause(TIMING.read); });
    let answer;
    try {
      [answer] = await Promise.all([request, animation]);
    } catch (error) {
      // Give the player their words back. Sending again is safe, even if the server did answer
      if (isCurrent()) { showFailure(error); setDraft(text); }
      return;
    }
    if (!isCurrent()) return;

    setReaction(answer.reaction);
    setLine(answer.reply);
    setPhase('react');
    await pause(Math.max(TIMING.react, typingTime(answer.reply)));

    setPlays((old) => [...old, { text: answer.message, outcome: answer.outcome, checks: answer.checks }]);
    setTriesLeft(answer.triesLeft);
    setPhase(answer.outcome);
    if (answer.outcome === 'refunded') return;
    await pause(TIMING.hold);

    if (answer.triesLeft > 0) { setPhase('aim'); return; }
    setReaction('dance');
    setLine(lines.outOfTries);
    setPhase('lost');
    await pause(TIMING.dance);
    setReaction('gloat');
  };

  return {
    phase, order, line, reaction, serviceMood, plays, triesLeft, draft, returning,
    send: () => { void send(); },
    setDraft: (text) => { setServiceMood(null); setDraft(text); },
    giveIdea: () => { setServiceMood(null); setDraft(lines.ideas[idea.current++ % lines.ideas.length]); },
    restart: () => {
      game.current = null;
      setReturning(true);
      setOrder(null);
      setPlays([]);
      setTriesLeft(MAX_TRIES);
      setDraft('');
      setServiceMood(null);
      setLine(lines.reboot);
      setPhase('boot');
      void boot(true);
    },
  };
}
