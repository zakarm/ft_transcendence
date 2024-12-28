import { useEffect, useState } from 'react';
import type { Rank } from '@/lib/ranks';
import { playSound } from '@/lib/sound';
import type { ArenaId, CharacterId, Style } from './arsenal';

/* What the server says about a match, online or not, as state for the pages. */

export type MatchMode = 'online' | 'private' | 'tournament' | 'computer' | 'local';

export interface ConnectionInfo {
  /** The player's seat: 1 or 2. */
  index: number;
  mode: MatchMode;
  roomName: string;
  arena: ArenaId;
  style: Style;
  /** Of seat 1, then seat 2. Nobody has one in the classic style. */
  characters: [CharacterId | null, CharacterId | null];
  user: number;
  user_image: string;
  username: string;
  user1: number;
  user1_image: string;
  username1: string;
  user2: number | null;
  user2_image: string;
  username2: string;
  table_color: string;
  ball_color: string;
  paddle_color: string;
  table_position: string;
  win_games: number;
  lose_games: number;
  total_games: number;
  scores: number;
  total_minutes: number;
  win_games2: number;
  lose_games2: number;
  total_games2: number;
  scores2: number;
  total_minutes2: number;
  level: number | null;
  rank: number | null;
  level2: number | null;
  rank2: number | null;
  crest: Rank | null;
  crest2: Rank | null;
}

/** What players do between finding each other and the match. */
export interface LobbyState {
  /** On the clock of performance.now(). */
  endsAt: number;
  /** Seats that accepted the match. */
  accepted: number[];
  /** By seat. The opponent's character stays secret. */
  picks: Record<number, { character: string | null; locked: boolean }>;
}

/** What a ranked match was worth: experience in Pong, and a change of the rating in air hockey. */
export interface Reward {
  experience?: number;
  rating_before?: number;
  rating_after?: number;
  rank_before: number;
  rank_after: number;
  /** The tier and division. Null before the first ranked match. */
  crest_before: Rank | null;
  crest_after: Rank | null;
}

export interface Rematch {
  /** Who asked for one. */
  seats: number[];
  isPossible: boolean;
}

export interface Scores {
  user1: number;
  user2: number;
}

export interface MatchResult {
  winnerSeat: 1 | 2;
  /** The saved match, or null for one that isn't kept. */
  recordId: number | null;
  summary: {
    seconds: number;
    longest_rally: number;
    top_ball_speed: number;
    points: {
      seat: 1 | 2;
      seconds: number;
      rally_seconds: number;
      hits: number;
      top_speed: number;
      z: number;
      last_hit: 1 | 2 | null;
    }[];
  };
}

/* A countdown is heard for its last seconds only. */
const COUNT_ALOUD = 5;

const unknown: ConnectionInfo = {
  index: 0,
  mode: 'online',
  roomName: '',
  arena: 'court',
  style: 'classic',
  characters: [null, null],
  user: 0,
  user_image: '',
  username: '',
  user1: 0,
  user1_image: '',
  username1: '',
  user2: null,
  user2_image: '',
  username2: '',
  table_color: '#161625',
  ball_color: '#ffffff',
  paddle_color: '#ff4655',
  table_position: '6,8,0',
  win_games: 0,
  lose_games: 0,
  total_games: 0,
  scores: 0,
  total_minutes: 0,
  win_games2: 0,
  lose_games2: 0,
  total_games2: 0,
  scores2: 0,
  total_minutes2: 0,
  level: null,
  rank: null,
  level2: null,
  rank2: null,
  crest: null,
  crest2: null,
};

const noLobby: LobbyState = { endsAt: 0, accepted: [], picks: {} };
const noRematch: Rematch = { seats: [], isPossible: true };

export default function useMatchMessages() {
  const [gameState, setGameState] = useState<string>('lobby');
  const [connectionInfo, setConnectionInfo] = useState<ConnectionInfo>(unknown);
  const [countDown, setCountDown] = useState<number>(15);
  const [scores, setScores] = useState<Scores>({ user1: 0, user2: 0 });
  const [result, setResult] = useState<MatchResult | null>(null);

  const [lobby, setLobby] = useState<LobbyState>(noLobby);
  const [wasRequeued, setWasRequeued] = useState(false);
  const [reward, setReward] = useState<Reward | null>(null);
  const [rematch, setRematch] = useState<Rematch>(noRematch);

  // The end of a match is heard with its banner, in MatchResult
  useEffect(() => {
    if (gameState === 'found') playSound('found');
    else if (gameState === 'winnerpage') playSound('victory');
  }, [gameState]);

  const startOver = () => {
    setScores({ user1: 0, user2: 0 });
    setResult(null);
    setReward(null);
    setRematch(noRematch);
  };

  const handleMessage = (message: any) => {
    switch (message.action) {
      case 'created':
      case 'reconnected':
        setGameState('lobby');
        break;
      case 'requeued':
        setWasRequeued(true);
        setGameState('lobby');
        break;
      case 'found':
      case 'select':
        if (message.action === 'select') startOver();
        setLobby({
          endsAt: performance.now() + message.seconds * 1000,
          accepted: message.accepted ?? [],
          picks: message.picks ?? {},
        });
        setGameState(message.action);
        break;
      case 'missed':
      case 'full':
        setGameState(message.action);
        break;
      case 'reward':
        setReward(message);
        break;
      case 'rematch':
        setRematch({ seats: message.seats, isPossible: message.is_possible });
        break;
      case 'connection_ack':
        setConnectionInfo((prev) => ({
          ...prev,
          index: message.index,
          mode: message.mode,
          roomName: message.Room_name,
          user: message.User,
          user_image: message.image_url,
          username: message.username,
          table_color: message.table_color,
          ball_color: message.ball_color,
          paddle_color: message.paddle_color,
          table_position: message.table_position,
          win_games: message.win_games,
          lose_games: message.lose_games,
          total_games: message.total_games,
          scores: message.scores,
          total_minutes: message.total_minutes,
          level: message.level,
          rank: message.rank,
        }));
        break;
      case 'opponents':
        // The server names the players again when somebody comes back
        setGameState((last) => (last === 'reconnecting' ? last : 'opponentFound'));
        startOver();
        setConnectionInfo((prev) => ({
          ...prev,
          arena: message.arena,
          style: message.style,
          characters: message.characters,
          user1: message.user1,
          user1_image: message.user1_image_url,
          username1: message.user1_username,
          user2: message.user2,
          user2_image: message.user2_image_url,
          username2: message.user2_username,
          win_games: message.win_games,
          lose_games: message.lose_games,
          total_games: message.total_games,
          scores: message.score,
          total_minutes: message.total_minutes,
          win_games2: message.win_games2,
          lose_games2: message.lose_games2,
          total_games2: message.total_games2,
          scores2: message.score2,
          total_minutes2: message.total_minutes2,
          level: message.level,
          rank: message.rank,
          level2: message.level2,
          rank2: message.rank2,
          crest: message.crest,
          crest2: message.crest2,
        }));
        break;
      case 'load_game':
      case 'start_game':
      case 'reconnecting':
      case 'pause':
        setGameState(message.action);
        break;
      case 'countdown':
        setCountDown(message.count);
        if (message.count <= COUNT_ALOUD) playSound('count');
        break;
      case 'score':
        setScores({ user1: message.user1score, user2: message.user2score });
        break;
      case 'end_game':
        setResult({ winnerSeat: message.winner_seat, recordId: message.record_id, summary: message.summary });
        setGameState(message.status === 'winner' ? 'winner' : 'loser');
        break;
    }
  };

  return {
    gameState,
    setGameState,
    connectionInfo,
    countDown,
    scores,
    result,
    lobby,
    wasRequeued,
    reward,
    rematch,
    handleMessage,
  };
}
