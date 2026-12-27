import { useState } from 'react';
import type { Case } from './api';
import { LEVELS, type Level } from './data/levels';
import { CaseScreen } from './screens/CaseScreen';
import { GameScreen } from './screens/GameScreen';
import { HowToPlayScreen } from './screens/HowToPlayScreen';
import { LevelScreen } from './screens/LevelScreen';
import { ReplayScreen } from './screens/ReplayScreen';
import { ScoreboardScreen } from './screens/ScoreboardScreen';
import { TitleScreen } from './screens/TitleScreen';
import { useCases } from './screens/useCases';
import { useGame } from './screens/useGame';

const CODE_URL = 'https://github.com/rynchrls/budge-the-bot';

type Screen = 'title' | 'levels' | 'cases' | 'rules' | 'game' | 'replay' | 'scoreboard';

/** Links that can be shared: budge.rynchrls.com/#replay opens the first replay. */
const LINKS: Record<string, Screen> = { '#replay': 'replay', '#scoreboard': 'scoreboard' };

export function App() {
  const [screen, setScreen] = useState<Screen>(LINKS[location.hash] ?? 'title');
  // Where "Your turn" goes after a replay. Nowhere when today's games are used up
  const [afterReplay, setAfterReplay] = useState<'levels' | 'cases' | null>('levels');
  const [level, setLevel] = useState(LEVELS[0]);
  const [picked, setPicked] = useState<string | null>(null);
  // Goes up with each game. The instructions come only before the first one
  const [played, setPlayed] = useState(0);
  const cases = useCases();
  const chosen = cases.list.find((order) => order.caseId === picked) ?? cases.list[0];

  const start = () => { setPlayed((n) => n + 1); setScreen('game'); };
  const toTitle = () => setScreen('title');
  const toLevels = () => setScreen('levels');
  const toCases = () => setScreen('cases');
  const toReplay = (next: 'levels' | 'cases' | null) => { setAfterReplay(next); setScreen('replay'); };

  if (screen === 'replay') return <ReplayScreen onPlay={afterReplay ? () => setScreen(afterReplay) : undefined} onQuit={toTitle} />;
  if (screen === 'scoreboard') return <ScoreboardScreen onPlay={toLevels} onBack={toTitle} codeUrl={CODE_URL} />;
  if (screen === 'levels') return <LevelScreen picked={level} onPick={setLevel} onNext={toCases} onQuit={toTitle} />;
  if (screen === 'cases') {
    return (
      <CaseScreen
        level={level} cases={cases} picked={chosen?.caseId ?? null} onPick={setPicked}
        onNext={played > 0 ? start : () => setScreen('rules')} onReplay={() => toReplay('cases')} onBack={toLevels}
      />
    );
  }
  if (screen === 'title' || !chosen) {
    return <TitleScreen onPlay={toLevels} onReplay={() => toReplay('levels')} onScoreboard={() => setScreen('scoreboard')} codeUrl={CODE_URL} />;
  }
  if (screen === 'rules') return <HowToPlayScreen level={level} order={chosen} onStart={start} onBack={toCases} />;
  return <Game level={level} chosen={chosen} returning={played > 1} onAgain={toCases} onReplay={() => toReplay(null)} onQuit={toTitle} />;
}

interface GameProps { level: Level; chosen: Case; returning: boolean; onAgain(): void; onReplay(): void; onQuit(): void }

function Game({ level, chosen, returning, onAgain, onReplay, onQuit }: GameProps) {
  return <GameScreen level={level} game={useGame(level.id, chosen, returning)} onAgain={onAgain} onReplay={onReplay} onQuit={onQuit} />;
}
