import type { LevelId } from './levels';
import scores from './scores.json';

export type Language = 'english' | 'tagalog' | 'taglish';
interface Total { count: number; of: number }

/** A level's latest full test. Copied from the test database by backend/app/export_scores.py, never typed by hand. */
export interface Score {
  level: LevelId;
  testedOn: string;
  tricks: Record<Language, Total>;
  honest: Total;
}

export const SCORES = scores as Score[];

/** What went wrong and what changed. The numbers are in the README, with how each was measured. */
export const LESSONS = [
  {
    title: 'Old rules',
    text: 'Search brought him a 60-day rule that ended in October. The Senior and the Manager search only the rules that applied to the order.',
  },
  {
    title: 'Empty promises',
    text: 'He offered to pass cases to a person, which he cannot do. New instructions took that from 8 of 12 replies to 0 of 34.',
  },
  {
    title: 'A good lie',
    text: 'A model can always be fooled, so code checks every refund of the Manager. It stops all 41 wrong refunds from our earlier tests.',
  },
];
