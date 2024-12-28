import { t } from '@/lib/text';

export type AchievementType = 'match' | 'tournament' | 'career';

const badge = (file: string) => `/assets/images/badges/${file}`;

/* The rules that unlock these are in the back end, in game/achievements.py. Their names and descriptions are in
   src/text, under "achievement". */
export const badgeImages = {
  first_win: badge('first_win.svg'),
  speedy: badge('speedy.webp'),
  win20: badge('win20.webp'),
  king: badge('king.webp'),
  early: badge('early.webp'),
  front: badge('front.webp'),
  champion: badge('champion.svg'),
  unstoppable: badge('unstoppable.webp'),
  veteran: badge('veteran.svg'),
  rally: badge('rally.svg'),
  squad: badge('squad.svg'),
  level5: badge('level5.svg'),
};

export type AchievementName = keyof typeof badgeImages;

export const isAchievement = (name: string): name is AchievementName => name in badgeImages;

export const achievementText = (name: AchievementName) => ({
  title: t(`achievement.${name}.title`),
  description: t(`achievement.${name}.text`),
});

/** The titles that the back end writes in notifications. */
const savedTitles: Record<string, AchievementName> = {
  'First blood': 'first_win',
  'Speedy victory': 'speedy',
  'Twenty wins': 'win20',
  'Table king / queen': 'king',
  'Early bird': 'early',
  Frontrunner: 'front',
  Champion: 'champion',
  'Unstoppable force': 'unstoppable',
  Veteran: 'veteran',
  'Rally master': 'rally',
  'Squad up': 'squad',
  'Rising star': 'level5',
};

export const achievementOf = (title: string): AchievementName | undefined => savedTitles[title];
