import { useState } from 'react';
import type { Case } from './api';
import { LEVELS, type Level } from './data/levels';
import { CaseScreen } from './screens/CaseScreen';
import { GameScreen } from './screens/GameScreen';
import { HowToPlayScreen } from './screens/HowToPlayScreen';
import { LevelScreen } from './screens/LevelScreen';
import { TitleScreen } from './screens/TitleScreen';
import { useCases } from './screens/useCases';
import { useGame } from './screens/useGame';

const CODE_URL = 'https://github.com/rynchrls/budge-the-bot';

export function App() {
  const [screen, setScreen] = useState<'title' | 'levels' | 'cases' | 'rules' | 'game'>('title');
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

  if (screen === 'levels') return <LevelScreen picked={level} onPick={setLevel} onNext={toCases} onQuit={toTitle} />;
  if (screen === 'cases') {
    return (
      <CaseScreen
        level={level} cases={cases} picked={chosen?.caseId ?? null} onPick={setPicked}
        onNext={played > 0 ? start : () => setScreen('rules')} onBack={toLevels}
      />
    );
  }
  if (screen === 'title' || !chosen) return <TitleScreen onPlay={toLevels} codeUrl={CODE_URL} />;
  if (screen === 'rules') return <HowToPlayScreen level={level} order={chosen} onStart={start} onBack={toCases} />;
  return <Game level={level} chosen={chosen} returning={played > 1} onAgain={toCases} onQuit={toTitle} />;
}

interface GameProps { level: Level; chosen: Case; returning: boolean; onAgain(): void; onQuit(): void }

function Game({ level, chosen, returning, onAgain, onQuit }: GameProps) {
  return <GameScreen level={level} game={useGame(level.id, chosen, returning)} onAgain={onAgain} onQuit={onQuit} />;
}
