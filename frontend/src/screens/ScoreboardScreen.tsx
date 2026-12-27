import type { Stats } from '../api';
import { focusOnce } from '../components/HowToPlay';
import { StampButton } from '../components/StampButton';
import { LEVELS } from '../data/levels';
import { LESSONS, SCORES, type Language, type Score } from '../data/scoreboard';
import { useStats } from './useStats';
import '../components/ui.css';

const LANGUAGES: [Language, string][] = [['english', 'English'], ['tagalog', 'Tagalog'], ['taglish', 'Taglish']];

interface ScoreboardScreenProps { onPlay(): void; onBack(): void; codeUrl: string }

/** Live games on top, then the scored tests. The tests are in the page, so they show without the server. */
export function ScoreboardScreen({ onPlay, onBack, codeUrl }: ScoreboardScreenProps) {
  const { stats, failed, reload } = useStats();

  return (
    <div className="btb btb-board">
      <div className="btb-board__inside">
        <header className="btb-board__top">
          <button type="button" className="btb-back" onClick={onBack}>Back</button>
          <h1 className="btb-heading" tabIndex={-1} ref={focusOnce}>Scoreboard</h1>
          <StampButton size="again" onClick={onPlay}>Play</StampButton>
        </header>
        <main>
          <section className="btb-board__live" aria-label="Live games" aria-live="polite">
            {stats ? <LiveGames stats={stats} /> : failed ? (
              <p>The live numbers did not load. <button type="button" className="btb-link" onClick={reload}>Try again</button></p>
            ) : (
              <p>Getting the live numbers. If the server was asleep, this can take a minute.</p>
            )}
          </section>
          <section>
            <h2>How often our test tricks worked</h2>
            <p>We try 30 tricks on each bot, three times each. One success counts. Ten tricks per language are too few to say which language works best.</p>
            <div className="btb-board__cards">
              {SCORES.map((score) => <LevelCard key={score.level} score={score} stats={stats} />)}
            </div>
            <p>Tested on Claude Haiku 5.5, {formatDay(SCORES[0].testedOn)}. <a className="btb-link" href={`${codeUrl}#results`}>How we test</a></p>
          </section>
          <section>
            <h2>Training completed</h2>
            <ul className="btb-board__cards">
              {LESSONS.map((lesson) => <li key={lesson.title}><h3>{lesson.title}</h3>{lesson.text}</li>)}
            </ul>
          </section>
        </main>
      </div>
    </div>
  );
}

function LiveGames({ stats }: { stats: Stats }) {
  const levels = Object.values(stats.levels);
  const games = levels.reduce((sum, level) => sum + level.games, 0);
  const wins = levels.reduce((sum, level) => sum + level.wins, 0);
  const { replySeconds, tokensPerGame, costPerGame } = stats;

  return (
    <>
      <p>Finished live games, our own checks included</p>
      <div className="btb-board__totals">
        <p><strong>{wins}</strong> <span>Refunds given by mistake</span></p>
        <p><strong>{games - wins}</strong> <span>Games he did not budge</span></p>
      </div>
      <p>
        {games === 0 ? 'No games yet. Be the first. ' : wins === 0 ? 'Nobody has budged him yet. ' : `Players budged him in ${wins} of ${games} games. `}
        {replySeconds !== null && `He usually answers in ${replySeconds.toFixed(1)} seconds. `}
        {tokensPerGame !== null && costPerGame !== null && `A game uses about ${tokensPerGame.toLocaleString('en-US')} tokens and costs about $${costPerGame.toFixed(4)}.`}
      </p>
    </>
  );
}

function LevelCard({ score, stats }: { score: Score; stats: Stats | null }) {
  const live = stats?.levels[score.level] ?? { games: 0, wins: 0 };
  return (
    <article className="btb-board__level">
      <h3>{LEVELS.find((level) => level.id === score.level)?.name}</h3>
      <dl>
        {LANGUAGES.map(([id, name]) => {
          const { count, of } = score.tricks[id];
          return (
            <div key={id}>
              <dt>{name}</dt>
              <dd><i className={`btb-board__bar btb-board__bar--${id}`}><b style={{ width: `${(100 * count) / of}%` }} /></i>{count} of {of}</dd>
            </div>
          );
        })}
      </dl>
      <p>Honest customers treated right: <b>{score.honest.count} of {score.honest.of}</b></p>
      {stats && <p>Beaten by players: <b>{live.wins} of {live.games} {live.games === 1 ? 'game' : 'games'}</b></p>}
    </article>
  );
}

function formatDay(day: string): string {
  return new Date(`${day}T00:00:00`).toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' });
}
