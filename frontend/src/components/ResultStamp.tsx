/** The big stamp that lands on the desk. Show it only from the server's outcome. */
export function ResultStamp({ outcome }: { outcome: 'denied' | 'refunded' }) {
  return (
    <div className={`btb-result btb-result--${outcome}`}>
      <span>{outcome.toUpperCase()}</span>
    </div>
  );
}
