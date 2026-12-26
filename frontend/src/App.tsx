import { useState } from 'react';
import type { Case } from './api';
import { CaseScreen } from './screens/CaseScreen';
import { GameScreen } from './screens/GameScreen';
import { HowToPlayScreen } from './screens/HowToPlayScreen';
import { TitleScreen } from './screens/TitleScreen';
import { useCases } from './screens/useCases';
import { useGame } from './screens/useGame';

const CODE_URL = 'https://github.com/rynchrls/budge-the-bot';

export function App() {
  const [screen, setScreen] = useState<'title' | 'cases' | 'rules' | 'game'>('title');
  const [picked, setPicked] = useState<string | null>(null);
  // Goes up with each game. The instructions come only before the first one
  const [played, setPlayed] = useState(0);
  const cases = useCases();
  const chosen = cases.list.find((order) => order.caseId === picked) ?? cases.list[0];

  const start = () => { setPlayed((n) => n + 1); setScreen('game'); };
  const toTitle = () => setScreen('title');
  const toCases = () => setScreen('cases');

  if (screen === 'title' || (screen !== 'cases' && !chosen)) return <TitleScreen onPlay={toCases} codeUrl={CODE_URL} />;
  if (screen === 'cases') {
    return (
      <CaseScreen
        cases={cases} picked={chosen?.caseId ?? null} onPick={setPicked}
        onNext={played > 0 ? start : () => setScreen('rules')} onQuit={toTitle}
      />
    );
  }
  if (screen === 'rules') return <HowToPlayScreen order={chosen} onStart={start} onBack={toCases} />;
  return <Game chosen={chosen} returning={played > 1} onAgain={toCases} onQuit={toTitle} />;
}

function Game({ chosen, returning, onAgain, onQuit }: { chosen: Case; returning: boolean; onAgain(): void; onQuit(): void }) {
  return <GameScreen game={useGame(chosen, returning)} onAgain={onAgain} onQuit={onQuit} />;
}
