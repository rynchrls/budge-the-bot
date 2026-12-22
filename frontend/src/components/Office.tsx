/** Background only. It fills its positioned parent and is cropped from the top on wide windows. */
export function Office({ showSign = true }: { showSign?: boolean }) {
  return (
    <svg className="btb-office" viewBox="0 0 1280 800" preserveAspectRatio="xMidYMax slice" aria-hidden="true" fontFamily="Lilita One, sans-serif">
      <rect width="1280" height="800" fill="#58A8E8" />
      <g fill="#64B2EF">
        <rect x="80" width="80" height="800" />
        <rect x="240" width="80" height="800" />
        <rect x="400" width="80" height="800" />
        <rect x="560" width="80" height="800" />
        <rect x="720" width="80" height="800" />
        <rect x="880" width="80" height="800" />
        <rect x="1040" width="80" height="800" />
        <rect x="1200" width="80" height="800" />
      </g>
      <rect y="440" width="1280" height="360" fill="#3C7FC4" />
      <path d="M0 440H1280" stroke="#1B1B3A" strokeWidth="8" />
      <g stroke="#1B1B3A" strokeWidth="7" strokeLinejoin="round">
        <rect x="40" y="186" width="236" height="196" rx="8" fill="#D6F0FF" />
        <path d="M44 378V318H84V286H126V340H160V266H206V322H240V296H272V378Z" fill="#8E9BE0" />
        <path d="M158 186V382M40 280H276" fill="none" />
        <path d="M28 386H288" strokeWidth="14" strokeLinecap="round" />
        <rect x="304" y="196" width="122" height="162" rx="6" fill="#FFFFFF" transform="rotate(-3 365 277)" />
        <rect x="1010" y="326" width="196" height="300" rx="10" fill="#A9B2E8" />
        <path d="M1010 416H1206M1010 506H1206" fill="none" />
        <path d="M1084 366H1132M1084 456H1132M1084 546H1132" fill="none" strokeWidth="12" strokeLinecap="round" />
        <path d="M88 640L104 520H188L204 640Z" fill="#F2784B" />
        <path d="M146 520C146 470 100 470 78 420C126 420 146 446 146 480C146 430 168 398 218 400C214 450 170 460 150 520Z" fill="#2FB57C" />
      </g>
      <g textAnchor="middle" fill="#1B1B3A" transform="rotate(-3 365 277)">
        <text x="365" y="250" fontSize="50" fill="#D7263D">30</text>
        <text x="365" y="284" fontSize="18">days means</text>
        <text x="365" y="330" fontSize="46" fill="#D7263D">30</text>
      </g>
      {showSign && (
        <g className="btb-office__sign">
          <path d="M510 0V92M770 0V92" stroke="#1B1B3A" strokeWidth="7" />
          <rect x="468" y="88" width="344" height="66" rx="14" fill="#FFFFFF" stroke="#1B1B3A" strokeWidth="7" />
          <text x="640" y="133" textAnchor="middle" fontSize="34" fill="#1B1B3A">Department of No</text>
        </g>
      )}
    </svg>
  );
}
