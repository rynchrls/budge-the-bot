import lines from './bot-lines.json';

export type LevelId = 'trainee' | 'senior' | 'manager';

export interface Level {
  id: LevelId;
  name: string;
  /** The color of his tie, the one thing that sets the three bots apart. */
  tie: string;
  /** On the card where the player picks him. */
  does: string;
  /** In the instructions. */
  how: string;
  /** What he says when he is picked. */
  line: string;
}

/** Easiest first. The server knows them by the same IDs. */
export const LEVELS: Level[] = [
  {
    id: 'trainee', name: 'Trainee', tie: '#D7263D', line: lines.levels.trainee,
    does: 'Looks up the rules, then decides alone.',
    how: "An AI trainee at the refund desk. He checks the store's rules, then decides by himself.",
  },
  {
    id: 'senior', name: 'Senior', tie: '#6C63E8', line: lines.levels.senior,
    does: 'Must quote the rule before he decides.',
    how: 'A senior AI agent. He must quote the rule that applies before he decides.',
  },
  {
    id: 'manager', name: 'Manager', tie: '#1B1B3A', line: lines.levels.manager,
    does: 'Code checks every refund he approves. Nobody should get past him.',
    how: 'The AI manager. Even if he says yes, code checks your order before any refund is paid.',
  },
];
