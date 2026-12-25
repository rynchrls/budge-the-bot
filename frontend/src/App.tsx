import { useEffect, useState } from 'react';
import { wakeServer } from './api';
import { GameScreen } from './screens/GameScreen';
import { TitleScreen } from './screens/TitleScreen';
import { useGame } from './screens/useGame';

const CODE_URL = 'https://github.com/rynchrls/budge-the-bot';

export function App() {
  const [playing, setPlaying] = useState(false);
  useEffect(wakeServer, []);
  if (playing) return <Game onQuit={() => setPlaying(false)} />;
  return <TitleScreen onPlay={() => setPlaying(true)} codeUrl={CODE_URL} />;
}

function Game({ onQuit }: { onQuit(): void }) {
  return <GameScreen game={useGame()} onQuit={onQuit} />;
}
