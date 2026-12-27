import { EYE_LINES, MOUTHS, resolvePose, type Look, type Mood } from './botPoses';
import { Moving } from './Moving';
import './bot.css';

export interface BotFigureProps {
  mood: Mood;
  /** True while his line is being typed out. Swaps the mouth for a talking one. */
  talking?: boolean;
  /** Where the eyes point, in SVG units. Poses that lock their gaze ignore it. */
  look?: Look;
  /** Shows his level. Colors are in data/levels.ts. */
  tieColor?: string;
  className?: string;
}

const px = (n: number) => `${n}px`;

/** The drawing only. Hidden props do not animate, to save phone batteries. No timers and no listeners: give it a mood and it holds that pose. */
export function BotFigure({ mood, talking = false, look, tieColor = '#D7263D', className }: BotFigureProps) {
  const p = resolvePose(mood, talking, look);
  return (
    <svg aria-hidden="true" className={className} viewBox="0 0 360 340" width="100%" style={{ display: "block", overflow: "visible" }}>
      <g style={{ transform: p.lean, transformOrigin: "180px 340px", transition: "transform 0.28s cubic-bezier(0.3, 1.5, 0.5, 1)" }}>
        <Moving animation={p.bodyAnim} origin="180px 340px">
          <g style={{ animation: "botBreathe 2.6s ease-in-out infinite" }}>
            <path d="M84 350V262C84 226 112 208 146 208H214C248 208 276 226 276 262V350Z" fill="#FFFFFF" stroke="#1B1B3A" strokeWidth="9" />
            <path d="M146 210L180 246L214 210" fill="#D6F0FF" stroke="#1B1B3A" strokeWidth="8" strokeLinejoin="round" />
            <g style={{ transform: p.tie, transformOrigin: "180px 244px", transition: "transform 0.3s cubic-bezier(0.3, 1.6, 0.5, 1)" }}>
              <path d="M168 240H192L188 258L202 318L180 338L158 318L172 258Z" fill={tieColor} stroke="#1B1B3A" strokeWidth="7" strokeLinejoin="round" />
            </g>
            <rect x="216" y="272" width="46" height="30" rx="6" fill="#FFC931" stroke="#1B1B3A" strokeWidth="6" />
            <text x="239" y="294" textAnchor="middle" fontFamily="Lilita One, sans-serif" fontSize="18" fill="#1B1B3A">BOT</text>
            <rect x="62" y="30" width="236" height="176" rx="52" fill={p.skin} stroke="#1B1B3A" strokeWidth="10" style={{ transition: "fill 0.25s" }} />
            <path d="M104 50C120 44 136 42 150 42" fill="none" stroke="#FFF1B8" strokeWidth="8" strokeLinecap="round" />
            <rect x="86" y="72" width="188" height="108" rx="34" fill="#1B1B3A" />
            <g className="btb-bot__part" opacity={p.cheeks} fill="#FF7A9C">
              <ellipse cx="112" cy="150" rx="15" ry="9" />
              <ellipse cx="248" cy="150" rx="15" ry="9" />
            </g>
            <g style={{ transform: `translate(${p.lx}px, ${p.ly}px)`, transition: "transform 0.12s linear" }}>
              <Moving animation={p.eyeAnim}>
                <g className="btb-bot__part" opacity={p.round}>
                  <rect className="btb-bot__eye" style={{ x: px(p.e1x), y: px(p.ey), width: px(p.ew), height: px(p.eh), rx: px(p.er) }} fill="#7CF5D6" />
                  <rect className="btb-bot__eye" style={{ x: px(p.e2x), y: px(p.ey), width: px(p.ew), height: px(p.eh), rx: px(p.er) }} fill="#7CF5D6" />
                </g>
                {EYE_LINES.map((d) => (
                  <path key={d} className="btb-bot__part" d={d} opacity={d === p.arcs ? p.arcO : 0} fill="none" stroke="#7CF5D6" strokeWidth="10" strokeLinecap="round" strokeLinejoin="round" />
                ))}
                <g className="btb-bot__part" opacity={p.stern}>
                  <path d="M104 80L164 104V76H104Z" fill="#1B1B3A" />
                  <path d="M256 80L196 104V76H256Z" fill="#1B1B3A" />
                </g>
              </Moving>
              {MOUTHS.map((d) => (
                <path key={d} className="btb-bot__part" d={d} opacity={d === p.mouth ? p.mouthO : 0} fill={d === p.mouth ? p.mouthFill : "none"} stroke="#7CF5D6" strokeWidth="7" strokeLinecap="round" strokeLinejoin="round" />
              ))}
              <g className="btb-bot__part" opacity={p.talkO}>
                <ellipse cx="180" cy="157" rx="15" ry="11" fill="#7CF5D6" style={{ animation: p.talkAnim, transformOrigin: "180px 157px" }} />
              </g>
            </g>
            <g className="btb-bot__part" opacity={p.glasses} fill="none" stroke="#FFFFFF" strokeWidth="6">
              <circle cx="136" cy="118" r="29" />
              <circle cx="224" cy="118" r="29" />
              <path d="M165 114H195" />
            </g>
            <g className="btb-bot__part" opacity={p.static} style={{ animation: p.staticAnim }}>
              <rect x="92" y="88" width="120" height="9" fill="#FF5A7A" />
              <rect x="150" y="110" width="116" height="13" fill="#7CF5D6" />
              <rect x="94" y="136" width="80" height="8" fill="#FFC931" />
              <rect x="180" y="152" width="84" height="11" fill="#6C63E8" />
            </g>
            <g className="btb-bot__part" opacity={p.tears} fill="#BDEBFF" stroke="#1B1B3A" strokeWidth="5">
              <path d="M124 146C112 164 112 172 124 174C136 172 136 164 124 146Z" style={{ animation: p.tears ? "botFall 0.8s ease-in infinite" : undefined }} />
              <path d="M238 146C226 164 226 172 238 174C250 172 250 164 238 146Z" style={{ animation: p.tears ? "botFall 0.8s ease-in 0.35s infinite" : undefined }} />
            </g>
            <g style={{ transform: p.headset, transformOrigin: "180px 110px", transition: "transform 0.3s cubic-bezier(0.3, 1.6, 0.5, 1)" }}>
              <path d="M56 100C56 -12 304 -12 304 100" fill="none" stroke="#1B1B3A" strokeWidth="24" strokeLinecap="round" />
              <path d="M56 100C56 -12 304 -12 304 100" fill="none" stroke="#6C63E8" strokeWidth="10" strokeLinecap="round" />
              <rect x="30" y="88" width="44" height="74" rx="20" fill="#6C63E8" stroke="#1B1B3A" strokeWidth="9" />
              <rect x="286" y="88" width="44" height="74" rx="20" fill="#6C63E8" stroke="#1B1B3A" strokeWidth="9" />
              <path d="M50 160C54 204 92 208 126 200" fill="none" stroke="#1B1B3A" strokeWidth="9" strokeLinecap="round" />
              <rect x="116" y="188" width="38" height="22" rx="11" fill="#1B1B3A" />
            </g>
            <g className="btb-bot__part" opacity={p.sweat} fill="#BDEBFF" stroke="#1B1B3A" strokeWidth="5">
              <path d="M74 26C62 44 62 54 74 56C86 54 86 44 74 26Z" style={{ animation: p.sweat ? "botFall 0.9s ease-in infinite" : undefined }} />
              <path d="M288 26C276 44 276 54 288 56C300 54 300 44 288 26Z" style={{ animation: p.sweat ? "botFall 0.9s ease-in 0.4s infinite" : undefined }} />
            </g>
          </g>
          <g style={{ transform: p.left, transition: "transform 0.24s cubic-bezier(0.3, 1.5, 0.5, 1)" }}>
            <Moving animation={p.leftAnim}>
              <rect x="-24" y="22" width="48" height="26" rx="9" fill="#FFFFFF" stroke="#1B1B3A" strokeWidth="8" />
              <g className="btb-bot__part" opacity={p.mug}>
                <path d="M-70 -46H-20V8C-20 18 -28 24 -38 24H-52C-62 24 -70 18 -70 8Z" fill="#7CF5D6" stroke="#1B1B3A" strokeWidth="8" />
                <path d="M-58 -62C-64 -72 -52 -76 -58 -88M-36 -62C-42 -72 -30 -76 -36 -88" fill="none" stroke="#FFFFFF" strokeWidth="6" strokeLinecap="round" />
              </g>
              <g className="btb-bot__part" opacity={p.book}>
                <rect x="-46" y="-78" width="82" height="62" rx="6" fill="#D7263D" stroke="#1B1B3A" strokeWidth="8" />
                <text x="-4" y="-46" textAnchor="middle" fontFamily="Lilita One, sans-serif" fontSize="19" fill="#FFFFFF">RULES</text>
                <path d="M-32 -34H22" stroke="#FFFFFF" strokeWidth="5" />
              </g>
              <g className="btb-bot__part" opacity={p.paper}>
                <rect x="-18" y="-66" width="104" height="80" rx="5" fill="#FFFFFF" stroke="#1B1B3A" strokeWidth="7" />
                <path d="M0 -44H68M0 -28H68M0 -12H40" stroke="#B9C2EE" strokeWidth="7" />
              </g>
              <path d="M-32 -6C-32 -40 32 -40 32 -6V14C32 32 -32 32 -32 14Z" fill="#FFC931" stroke="#1B1B3A" strokeWidth="9" />
              <path d="M-11 -28V-8M10 -28V-8" stroke="#1B1B3A" strokeWidth="6" strokeLinecap="round" />
            </Moving>
          </g>
          <g style={{ transform: p.right, transition: "transform 0.2s cubic-bezier(0.3, 1.5, 0.5, 1)" }}>
            <Moving animation={p.rightAnim}>
              <rect x="-24" y="-46" width="48" height="26" rx="9" fill="#FFFFFF" stroke="#1B1B3A" strokeWidth="8" />
              <g className="btb-bot__part" opacity={p.stamp}>
                <rect x="-10" y="16" width="20" height="28" fill="#8A4B2A" stroke="#1B1B3A" strokeWidth="7" />
                <rect x="-34" y="40" width="68" height="22" rx="6" fill="#D7263D" stroke="#1B1B3A" strokeWidth="8" />
              </g>
              <path d="M-32 -12C-32 -30 32 -30 32 -12V8C32 38 -32 38 -32 8Z" fill="#FFC931" stroke="#1B1B3A" strokeWidth="9" />
              <path d="M-11 28V10M10 28V10" stroke="#1B1B3A" strokeWidth="6" strokeLinecap="round" />
            </Moving>
          </g>
          <g fontFamily="Lilita One, sans-serif" stroke="#1B1B3A" strokeWidth="9" strokeLinejoin="round" style={{ paintOrder: "stroke" }}>
            <g className="btb-bot__part" opacity={p.zzz} fill="#FFFFFF">
              <text x="296" y="52" fontSize="34" style={{ animation: p.zzz ? "botFloat 2s ease-out infinite" : undefined }}>Z</text>
              <text x="322" y="18" fontSize="46" style={{ animation: p.zzz ? "botFloat 2s ease-out 0.7s infinite" : undefined }}>Z</text>
            </g>
            <g className="btb-bot__part" opacity={p.ask} fill="#FFC931">
              <text x="308" y="40" fontSize="66">?</text>
            </g>
            <g className="btb-bot__part" opacity={p.hearts} fill="#FF7A9C">
              <path d="M320 40C306 26 288 44 320 66C352 44 334 26 320 40Z" strokeWidth="7" style={{ animation: p.hearts ? "botFloat 1.6s ease-out infinite" : undefined }} />
              <path d="M36 30C22 16 4 34 36 56C68 34 50 16 36 30Z" strokeWidth="7" style={{ animation: p.hearts ? "botFloat 1.6s ease-out 0.6s infinite" : undefined }} />
            </g>
            <g className="btb-bot__part" opacity={p.stars} fill="#FFC931">
              <path d="M92 -14L99 2L116 4L103 15L107 32L92 23L77 32L81 15L68 4L85 2Z" strokeWidth="6" />
              <path d="M268 -14L275 2L292 4L279 15L283 32L268 23L253 32L257 15L244 4L261 2Z" strokeWidth="6" />
            </g>
          </g>
        </Moving>
      </g>
    </svg>
  );
}
