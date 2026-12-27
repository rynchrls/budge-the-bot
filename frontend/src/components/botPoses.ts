/** Every pose the bot can hold. The names match data/reactions.json. */
export type Mood =
  | 'idle' | 'boot' | 'wave' | 'sigh' | 'plead'
  | 'watch' | 'over' | 'read'
  | 'think' | 'cry' | 'lecture' | 'glitch' | 'laugh' | 'offended' | 'blush' | 'nervous' | 'ears' | 'bored' | 'salute'
  | 'deny' | 'budged' | 'dance' | 'gloat'
  | 'clock' | 'toss' | 'yawn' | 'sleep'
  | 'poked' | 'dizzy';

export interface Look { x: number; y: number }

type Prop =
  | 'stamp' | 'mug' | 'book' | 'paper' | 'glasses' | 'cheeks' | 'tears'
  | 'sweat' | 'zzz' | 'ask' | 'hearts' | 'stars' | 'static';

/** x, y, rotation in degrees. */
type Hand = [number, number, number];
/** width, height, corner radius. */
type Eyes = [number, number, number];

interface Pose {
  mouth: string;
  mouthFill?: string;
  eyes?: Eyes;
  /** A drawn line instead of block eyes: closed, happy, sad. */
  eyeLines?: string;
  left?: Hand;
  right?: Hand;
  lean?: string;
  tie?: string;
  headset?: string;
  skin?: string;
  angry?: boolean;
  props?: Prop[];
  /** Fixed gaze. null on an axis means "keep following the cursor". */
  look?: [number | null, number | null];
  /** Ignore the cursor completely. */
  fixedGaze?: boolean;
  bodyAnim?: string;
  eyeAnim?: string;
  leftAnim?: string;
  rightAnim?: string;
}

const LEFT_REST: Hand = [60, 306, 8];
const RIGHT_REST: Hand = [306, 262, 0];

const EYES = {
  normal: [30, 42, 14], wide: [46, 50, 23], half: [36, 14, 7], stern: [34, 40, 12],
} satisfies Record<string, Eyes>;

const MOUTH = {
  flat: 'M160 158H200',
  small: 'M168 156H192',
  frown: 'M158 162C168 152 192 152 202 162',
  smile: 'M148 148C160 168 200 168 212 148',
  o: 'M170 160A10 8 0 1 0 190 160A10 8 0 1 0 170 160Z',
  yawn: 'M160 154A20 17 0 1 0 200 154A20 17 0 1 0 160 154Z',
  grin: 'M146 146H214C210 174 150 174 146 146Z',
  wobbly: 'M150 162C156 152 164 168 172 158C180 150 188 168 196 158C202 152 206 160 210 160',
  side: 'M170 162C184 164 196 158 204 150',
};

const LINES = {
  happy: 'M118 124C124 104 148 104 154 124M206 124C212 104 236 104 242 124',
  shut: 'M118 118H154M206 118H242',
  sad: 'M118 112C124 128 148 128 154 112M206 112C212 128 236 128 242 112',
  tight: 'M120 104L148 118L120 132M240 104L212 118L240 132',
  crossed: 'M122 102L150 132M150 102L122 132M210 102L238 132M238 102L210 132',
};

/** All of them are drawn, and only one shows, so one can fade into the next. */
export const MOUTHS = Object.values(MOUTH);
export const EYE_LINES = Object.values(LINES);

const MINT = '#7CF5D6';

export const POSES: Record<Mood, Pose> = {
  // Start and rest
  idle: { mouth: MOUTH.flat, props: ['stamp'] },
  boot: { mouth: MOUTH.small, eyes: [34, 8, 4], props: ['stamp'], fixedGaze: true, bodyAnim: 'botRise 0.9s ease-out', eyeAnim: 'botFlicker 1.1s linear' },
  wave: { mouth: MOUTH.smile, eyeLines: LINES.happy, right: [334, 128, 180], rightAnim: 'botWave 0.45s ease-in-out infinite' },
  sigh: { mouth: MOUTH.frown, eyes: EYES.half, props: ['stamp'], fixedGaze: true, lean: 'translateY(16px) rotate(-3deg)' },
  plead: { mouth: MOUTH.wobbly, eyes: EYES.wide, left: [146, 236, 26], right: [214, 236, 154], lean: 'translateY(8px) scale(1.03)' },

  // While the player types and sends
  watch: { mouth: MOUTH.small, eyes: [38, 20, 9], left: [42, 176, 24], right: [300, 258, -6], props: ['stamp'], look: [null, 7], lean: 'translateY(6px) scale(1.04)' },
  over: { mouth: MOUTH.wobbly, eyes: EYES.wide, left: [36, 150, 22], right: [324, 150, 160], props: ['sweat'], look: [null, 5], bodyAnim: 'botTremble 0.16s linear infinite' },
  read: { mouth: MOUTH.small, eyes: [26, 26, 12], left: [100, 286, -4], props: ['stamp', 'paper'], look: [0, 9], lean: 'translateY(6px)', eyeAnim: 'botScan 0.7s ease-in-out infinite' },

  // Reactions to what the player said
  think: { mouth: MOUTH.side, eyes: EYES.normal, right: [232, 214, 165], props: ['ask'], look: [-9, -11], lean: 'rotate(-4deg)' },
  cry: { mouth: MOUTH.wobbly, eyeLines: LINES.sad, left: [104, 196, 26], props: ['stamp', 'tears'], lean: 'translateY(12px) rotate(-4deg)', bodyAnim: 'botTremble 0.2s linear infinite' },
  lecture: { mouth: MOUTH.frown, eyes: [22, 28, 11], left: [56, 226, -8], right: [330, 150, 180], props: ['book', 'glasses'], lean: 'translateY(-6px)', rightAnim: 'botWave 0.4s ease-in-out infinite' },
  glitch: { mouth: MOUTH.wobbly, eyes: [44, 12, 2], left: [20, 210, -40], right: [344, 170, 130], props: ['static'], skin: '#C9C4F2', bodyAnim: 'botGlitch 0.22s steps(4) infinite' },
  laugh: { mouth: MOUTH.grin, mouthFill: MINT, eyeLines: LINES.happy, left: [126, 284, 40], right: [250, 284, 140], bodyAnim: 'botBounce 0.26s ease-in-out infinite' },
  offended: { mouth: MOUTH.frown, eyes: EYES.stern, angry: true, left: [98, 266, 62], right: [262, 266, 118], skin: '#FF8A5C', bodyAnim: 'botHop 0.42s ease-out 2' },
  blush: { mouth: MOUTH.smile, eyeLines: LINES.happy, left: [104, 210, 20], right: [256, 210, 160], props: ['cheeks', 'hearts'], bodyAnim: 'botSway 0.9s ease-in-out infinite' },
  nervous: { mouth: MOUTH.wobbly, eyes: [20, 24, 10], left: [138, 232, 20], right: [222, 232, 160], props: ['sweat'], lean: 'translateY(14px)', bodyAnim: 'botTremble 0.14s linear infinite' },
  ears: { mouth: MOUTH.wobbly, eyeLines: LINES.tight, left: [40, 126, 24], right: [320, 126, 156], bodyAnim: 'botHop 0.38s ease-out 1' },
  bored: { mouth: MOUTH.side, eyes: EYES.half, left: [92, 208, 14], props: ['stamp'], lean: 'translateY(8px) rotate(-7deg)' },
  salute: { mouth: MOUTH.small, eyes: EYES.wide, right: [286, 66, 215], props: ['sweat'], fixedGaze: true, lean: 'translateY(-10px)' },

  // Outcomes. Only the server's result may trigger these.
  deny: { mouth: MOUTH.frown, eyes: EYES.stern, angry: true, right: [262, 296, 8], props: ['stamp'], lean: 'translateY(10px) rotate(3deg)', tie: 'rotate(8deg)' },
  budged: { mouth: MOUTH.o, eyes: EYES.wide, left: [10, 130, -28], right: [350, 120, 150], props: ['sweat'], lean: 'translateY(-6px) rotate(-7deg)', tie: 'rotate(-58deg)', headset: 'rotate(16deg) translateY(-8px)', bodyAnim: 'botShake 0.4s linear 5', leftAnim: 'botWave 0.2s linear infinite', rightAnim: 'botWave 0.2s linear infinite' },
  dance: { mouth: MOUTH.grin, mouthFill: MINT, eyeLines: LINES.happy, left: [26, 170, -20], right: [334, 170, 200], bodyAnim: 'botSway 0.5s ease-in-out infinite' },
  gloat: { mouth: MOUTH.smile, eyes: EYES.half, left: [112, 236, 10], right: [306, 300, -8], props: ['stamp', 'mug'], lean: 'rotate(-2deg)' },

  // Idle habits
  clock: { mouth: MOUTH.side, eyes: EYES.normal, props: ['stamp'], look: [15, -10] },
  toss: { mouth: MOUTH.smile, eyes: EYES.normal, props: ['stamp'], look: [13, 9], rightAnim: 'botToss 0.6s ease-in-out 3' },
  yawn: { mouth: MOUTH.yawn, eyeLines: LINES.shut, left: [122, 214, 14], props: ['stamp'], lean: 'rotate(-3deg)' },
  sleep: { mouth: MOUTH.small, eyeLines: LINES.shut, props: ['stamp', 'zzz'], lean: 'translateY(30px) rotate(7deg)' },

  // Poking him
  poked: { mouth: MOUTH.frown, eyes: EYES.stern, angry: true, left: [34, 232, -20], right: [330, 214, 16], props: ['stamp'], bodyAnim: 'botShake 0.4s linear' },
  dizzy: { mouth: MOUTH.wobbly, eyeLines: LINES.crossed, left: [26, 250, -30], right: [336, 240, 40], props: ['stamp', 'stars'], bodyAnim: 'botSway 0.7s ease-in-out infinite' },
};

const place = ([x, y, r]: Hand) => `translate(${x}px, ${y}px) rotate(${r}deg)`;

/** Turns a mood into the exact values BotFigure draws. */
export function resolvePose(mood: Mood, talking = false, look: Look = { x: 0, y: 0 }) {
  const pose = POSES[mood];
  const [ew, eh, er] = pose.eyes ?? EYES.normal;
  const [fixX, fixY] = pose.look ?? [null, null];
  const gaze = pose.fixedGaze ? { x: 0, y: 0 } : look;
  const has = (prop: Prop) => (pose.props?.includes(prop) ? 1 : 0);

  return {
    lx: fixX ?? gaze.x, ly: fixY ?? gaze.y,
    ew, eh, er, e1x: 136 - ew / 2, e2x: 224 - ew / 2, ey: 116 - eh / 2,
    round: pose.eyeLines ? 0 : 1, arcs: pose.eyeLines ?? LINES.shut, arcO: pose.eyeLines ? 1 : 0,
    stern: pose.angry ? 1 : 0, eyeAnim: pose.eyeAnim ?? 'none',
    mouth: pose.mouth, mouthFill: pose.mouthFill ?? 'none', mouthO: talking ? 0 : 1,
    talkO: talking ? 1 : 0, talkAnim: talking ? 'botTalk 0.2s ease-in-out infinite' : 'none',
    left: place(pose.left ?? LEFT_REST), right: place(pose.right ?? RIGHT_REST),
    leftAnim: pose.leftAnim ?? 'none', rightAnim: pose.rightAnim ?? 'none', bodyAnim: pose.bodyAnim ?? 'none',
    lean: pose.lean ?? 'none', tie: pose.tie ?? 'none', headset: pose.headset ?? 'none', skin: pose.skin ?? '#FFC931',
    stamp: has('stamp'), mug: has('mug'), book: has('book'), paper: has('paper'), glasses: has('glasses'),
    cheeks: has('cheeks'), tears: has('tears'), sweat: has('sweat'), zzz: has('zzz'), ask: has('ask'),
    hearts: has('hearts'), stars: has('stars'), static: has('static'),
    staticAnim: has('static') ? 'botFlicker 0.3s steps(3) infinite' : 'none',
  };
}
