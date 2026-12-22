const TOTAL = 5;

/** Always says the number in words. The little forms are decoration. */
export function TriesCounter({ left }: { left: number }) {
  return (
    <div className="btb-tries">
      <span className="btb-tries__forms" aria-hidden="true">
        {Array.from({ length: TOTAL }, (_, i) => (
          <svg key={i} viewBox="0 0 26 32" width="18" height="22" opacity={i < left ? 1 : 0.28}>
            <path d="M2 2H17L24 9V30H2Z" fill="#FFFFFF" />
            <path d="M7 14H19M7 19H19M7 24H14" stroke="#1B1B3A" strokeWidth="2.5" />
          </svg>
        ))}
      </span>
      <span>{left === 1 ? '1 try left' : `${left} tries left`}</span>
    </div>
  );
}
