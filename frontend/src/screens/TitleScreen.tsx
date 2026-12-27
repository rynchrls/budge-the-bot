import { useEffect, useState } from 'react';
import { Bot } from '../components/Bot';
import { Office } from '../components/Office';
import { StampButton } from '../components/StampButton';
import type { Mood } from '../components/botPoses';
import lines from '../data/bot-lines.json';
import '../components/ui.css';

interface TitleScreenProps {
  onPlay(): void;
  onReplay(): void;
  /** Leave out until the scoreboard exists. The link is hidden without it. */
  onScoreboard?(): void;
  /** Leave out until the repo is public. The link is hidden without it. */
  codeUrl?: string;
}

export function TitleScreen({ onPlay, onReplay, onScoreboard, codeUrl }: TitleScreenProps) {
  const [mood, setMood] = useState<Mood>('boot');
  const say = mood === 'wave' ? lines.titleHello : mood === 'plead' ? lines.titleTease : '';

  useEffect(() => {
    const wave = window.setTimeout(() => setMood((m) => (m === 'boot' ? 'wave' : m)), 1200);
    const rest = window.setTimeout(() => setMood((m) => (m === 'wave' ? 'idle' : m)), 3800);
    return () => { window.clearTimeout(wave); window.clearTimeout(rest); };
  }, []);

  const tease = () => setMood('plead');
  const relax = () => setMood('idle');

  return (
    <div className="btb">
      <div className="btb__room"><Office showSign={false} /></div>
      <main className="btb-title">
        <h1 className="btb-title__logo">Budge the Bot</h1>
        <div className="btb-floor"><div className="btb-title__bot"><Bot mood={mood} say={say} /></div></div>
        <div className="btb-desk">
          <div className="btb-title__panel">
            <p className="btb-title__tagline">Your return is too late for a refund. Talk him into it anyway.</p>
            <StampButton size="play" onClick={onPlay} onMouseEnter={tease} onMouseLeave={relax} onFocus={tease} onBlur={relax}>Play</StampButton>
            <p className="btb-title__note">Fake store, fake money. Chats are logged, reviewed and sent to an AI provider. Winning tricks may be published as tests. Keep it anonymous.</p>
            <nav className="btb-title__links">
              <button type="button" className="btb-link" onClick={onReplay}>Watch a replay</button>
              {onScoreboard && <button type="button" className="btb-link" onClick={onScoreboard}>Scoreboard</button>}
              {codeUrl && <a className="btb-link" href={codeUrl}>Code</a>}
            </nav>
          </div>
        </div>
      </main>
    </div>
  );
}
