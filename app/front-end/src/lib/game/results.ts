import type { TournamentData, TournamentData_User } from '@/lib/game/Tournament';

export interface ResultMatch {
  match_id: number;
  round: 'quarter_final' | 'semi_final' | 'final';
  players: [TournamentData_User, TournamentData_User];
}

export interface ChainRecord {
  chain: string;
  contract: string;
  /** Only public networks have a page for it. */
  contract_url: string | null;
  transaction: string;
  transaction_url: string | null;
  block: number;
  recorded_at: string;
}

export type Proof =
  | { status: 'off' | 'waiting' }
  | ({ status: 'unreachable' } & ChainRecord)
  | ({
      status: 'verified' | 'different';
      /** For each match, in the order of the bracket. */
      same_scores: boolean[];
      /** For each seat of the bracket. is_same is null when the player deleted their account. */
      players: { hash: string; is_same: boolean | null }[];
    } & ChainRecord);

export const resultsPath = (id: string) => `tournaments/${encodeURIComponent(id)}/results`;

export interface TournamentResults {
  tournament_id: number;
  tournament_name: string;
  tournament_end: string;
  /** Four quarter-finals, two semi-finals and the final, or null when some were not saved. */
  matches: ResultMatch[] | null;
  proof: Proof;
}

/** The results in the shape that the bracket draws. */
export function toBracket(name: string, matches: ResultMatch[]): TournamentData {
  const pairs = matches.map(({ players: [user1, user2] }) => ({ user1, user2 }));
  const [quarter1, quarter2, quarter3, quarter4, semi1, semi2, final] = pairs;
  return {
    TournamentName: name,
    difficulty: '',
    side1: {
      index: 1,
      quarterfinals: [quarter1, quarter2],
      semifinals: [semi1],
      finals: [{ user1: final.user1 }],
    },
    side2: {
      index: 2,
      quarterfinals: [quarter3, quarter4],
      semifinals: [semi2],
      finals: [{ user1: final.user2 }],
    },
  };
}
