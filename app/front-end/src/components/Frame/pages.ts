import type { IconType } from 'react-icons';
import { FaRankingStar, FaTrophy } from 'react-icons/fa6';
import { IoGameController, IoPeople, IoStatsChart } from 'react-icons/io5';
import type { TextKey } from '@/lib/text';

export interface Page {
  href: string;
  label: TextKey;
  Icon: IconType;
  /** The addresses that belong to it. */
  covers: RegExp;
  /** What the page asks the back end for. It starts loading when the player points at the link. */
  data?: string;
}

/** The five places of the game, in the order of the menus. */
export const pages: Page[] = [
  {
    href: '/game',
    label: 'nav.play',
    Icon: IoGameController,
    covers: /^\/(game(?!\/(Local)?Tournament)|match)(\/|$)/,
  },
  {
    href: '/tournaments',
    label: 'nav.tournaments',
    Icon: FaTrophy,
    covers: /^\/(tournaments$|game\/(Local)?Tournament\/)/,
  },
  { href: '/rankings', label: 'nav.rankings', Icon: FaRankingStar, covers: /^\/rankings$/, data: 'leaderboard' },
  // The profile of somebody else is not your career
  { href: '/profile', label: 'nav.career', Icon: IoStatsChart, covers: /^\/profile$/, data: 'career/me' },
  { href: '/friends', label: 'nav.friends', Icon: IoPeople, covers: /^\/friends$/ },
];

/** Matches need the whole of a small screen. */
export const isMatch = (pathname: string) => /^\/game\/(?!Tournament\/[^/]+\/results)[^/]+/.test(pathname);

/** The name over a page on phones, where the page itself doesn't write it. */
export const nameOf = (pathname: string): TextKey | undefined =>
  pathname === '/game/hockey'
    ? 'rank.hockey'
    : pathname.startsWith('/settings')
      ? 'nav.settings'
      : pages.find(({ covers }) => covers.test(pathname))?.label;
