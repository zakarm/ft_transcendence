import type { ArenaId, CharacterId, Style } from '@/lib/game/arsenal';
import type { Ranks } from '@/lib/ranks';

/* What the lobby and its server agree on. See the back end's "party" app. */

export type Mode = 'duel' | 'four' | 'hockey';

/** Who a player without a party plays against. */
export type Against = 'online' | 'computer' | 'local';

export interface Choice {
  mode: Mode;
  style: Style;
  /** Null for a different one every time. */
  arena: ArenaId | null;
}

export interface Member {
  id: number;
  name: string;
  image_url: string | null;
  level: number;
  crests: Ranks;
  character: CharacterId | null;
  state: 'here' | 'away' | 'playing';
}

export interface Party {
  id: string;
  host: number;
  you: number;
  size: number;
  choice: Choice;
  members: Member[];
  invited: { id: number; name: string }[];
}

export type Problem =
  | 'closed'
  | 'uninvited'
  | 'full'
  | 'not_friends'
  | 'invited'
  | 'removed'
  | 'alone'
  | 'too_many'
  | 'away'
  | 'busy';

export type PartyMessage =
  | ({ action: 'party' } & Party)
  | { action: 'problem'; problem: Problem }
  | { action: 'launch'; link: string }
  | { action: 'moved' };

interface ModeFacts {
  /** How many can play it together. */
  size: number;
  image: string;
  /** The part of the picture that a card, which is wider than the picture, keeps in view. */
  focus: string;
  /** Where a match starts for a player without a party, for everybody there is to play against. */
  alone: Partial<Record<Against, string>>;
}

export const modes: Record<Mode, ModeFacts> = {
  duel: {
    size: 2,
    image: '/assets/images/art/table.jpg',
    focus: '50% 40%',
    alone: { online: '/game/RemoteMatchGame', computer: '/game/Computer', local: '/game/Local' },
  },
  four: {
    size: 4,
    image: '/assets/images/art/table-four.jpg',
    focus: '50% 45%',
    alone: { online: '/game/four' },
  },
  hockey: {
    size: 2,
    image: '/assets/images/art/hockey.jpg',
    focus: '50% 60%',
    alone: { online: '/game/hockey', computer: '/game/hockey?with=computer' },
  },
};

/** Whose ranks a mode shows. */
export const ladderOf = (mode: Mode) => (mode === 'hockey' ? 'hockey' : 'pong');

export const modeIds = Object.keys(modes) as Mode[];

export const isMode = (value: unknown): value is Mode => typeof value === 'string' && value in modes;

/** The party that the link of a notification leads to, if it is an invitation. */
export const partyOf = (link: string | null | undefined) => /\/game\?party=(\w+)$/.exec(link ?? '')?.[1] ?? null;
