/** The torn bottom of a receipt. Its parent needs position: relative and no bottom border. */
export function TornEdge() {
  return (
    <svg className="btb-torn" viewBox="0 0 236 16" preserveAspectRatio="none" aria-hidden="true">
      <path className="btb-torn__paper" d="M2 0L14 12L30 1L46 12L62 1L78 12L94 1L110 12L126 1L142 12L158 1L174 12L190 1L206 12L222 1L234 12V0" stroke="#1B1B3A" strokeWidth="4" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
      <path className="btb-torn__seam" d="M4 0H232" strokeWidth="6" />
    </svg>
  );
}
