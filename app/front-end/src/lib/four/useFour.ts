'use client';
import { fromServer } from '@/lib/serverWords';
import { useEffect, useRef, useState } from 'react';
import Cookies from 'js-cookie';
import api from '@/lib/api';
import type { ArenaId, CharacterId, Style } from '@/lib/game/arsenal';
import { getMatchChoice, matchChoiceQuery } from '@/lib/game/matchChoice';
import type { LobbyState, MatchMode, Rematch, Reward } from '@/lib/game/messages';
import { defaultColors, TableColors } from '@/lib/game/tableView';
import { playSound } from '@/lib/sound';
import { LIVES, SEATS } from './table';

export interface FourPlayer {
  seat: number;
  user_id: number | null;
  name: string;
  image_url: string | null;
  is_computer: boolean;
  character: CharacterId | null;
  level: number | null;
  rank: number | null;
}

/** Who waits for the match to start. */
export interface Waiting {
  players: FourPlayer[];
  /** Users who want computers in the empty seats. */
  votes: number[];
  is_party: boolean;
}

export interface Goal {
  /** Who lost a life. */
  seat: number;
  last_hit: number | null;
  lives: number;
  seconds: number;
  hits: number;
}

export interface FourResult {
  winner_seat: number;
  /** Seats, from the winner to the first who was out. */
  placing: number[];
  record_id: number | null;
  summary: {
    seconds: number;
    longest_rally: number;
    top_ball_speed: number;
    goals: Goal[];
    gave_up: Record<number, number>;
  };
}

export type Phase =
  | 'connecting'
  | 'waiting'
  | 'found'
  | 'missed'
  | 'select'
  | 'intro'
  | 'ready'
  | 'playing'
  | 'paused'
  | 'reconnecting'
  | 'over'
  | 'lost';

interface State {
  phase: Phase;
  userId: number | null;
  mode: MatchMode;
  matchId: string;
  colors: TableColors;
  arena: ArenaId;
  style: Style;
  players: FourPlayer[];
  waiting: Waiting | null;
  wasRequeued: boolean;
  lobby: LobbyState;
  lives: Record<number, number>;
  /** Who is out, the latest first. */
  placing: number[];
  countdown: number;
  result: FourResult | null;
  reward: Reward | null;
  rematch: Rematch;
  problem: string | null;
}

const fullLives = Object.fromEntries(SEATS.map((seat) => [seat, LIVES]));

const start: State = {
  phase: 'connecting',
  userId: null,
  mode: 'online',
  matchId: '',
  colors: defaultColors,
  arena: 'court',
  style: 'classic',
  players: [],
  waiting: null,
  wasRequeued: false,
  lobby: { endsAt: 0, accepted: [], picks: {} },
  lives: fullLives,
  placing: [],
  countdown: 0,
  result: null,
  reward: null,
  rematch: { seats: [], isPossible: true },
  problem: null,
};

/* What the server says becomes the state of the page. The table reads the "update" messages by itself. */
function next(state: State, message: any): State {
  switch (message.action) {
    case 'connection_ack':
      return {
        ...state,
        userId: message.User,
        mode: message.mode,
        matchId: message.Room_name,
        colors: {
          table_color: message.table_color,
          ball_color: message.ball_color,
          paddle_color: message.paddle_color,
        },
      };
    case 'table':
      // It also comes while the players of a finished match gather again
      return { ...state, phase: 'waiting', waiting: message, players: message.players };
    case 'requeued':
      return { ...state, phase: 'waiting', wasRequeued: true };
    case 'missed':
      return { ...state, phase: 'missed' };
    case 'found':
    case 'select':
      return {
        ...state,
        phase: message.action,
        lobby: {
          endsAt: performance.now() + message.seconds * 1000,
          accepted: message.accepted ?? [],
          picks: message.picks ?? {},
        },
      };
    case 'players': {
      const match = { mode: message.mode, arena: message.arena, style: message.style, players: message.players };
      if (message.is_running) return { ...state, ...match };
      const { lives, placing, result, reward, rematch } = start;
      return { ...state, ...match, phase: 'intro', lives, placing, result, reward, rematch };
    }
    case 'load_game':
      return { ...state, phase: 'ready' };
    case 'start_game':
      return { ...state, phase: 'playing' };
    case 'pause':
      return { ...state, phase: 'paused' };
    case 'reconnecting':
      return { ...state, phase: 'reconnecting' };
    case 'countdown':
      return { ...state, countdown: message.count };
    case 'score':
      return { ...state, lives: message.lives, placing: message.placing };
    case 'end_game':
      return { ...state, phase: 'over', result: message, lives: message.lives, placing: message.placing };
    case 'reward':
      return { ...state, reward: message };
    case 'rematch':
      return { ...state, rematch: { seats: message.seats, isPossible: message.is_possible } };
    case 'error':
      return { ...state, phase: 'lost', problem: fromServer(message.error) };
    case 'closed':
      if (state.phase === 'lost' || state.phase === 'missed') return state;
      if (state.phase === 'over') return { ...state, rematch: { ...state.rematch, isPossible: false } };
      return { ...state, phase: 'lost' };
    default:
      return state;
  }
}

export interface FourWish {
  /** The match of a party. */
  room: string | null;
  /** Play against three computers at once. */
  isPractice: boolean;
}

const socketUrl = (path: string, query = '') =>
  `${process.env.NEXT_PUBLIC_BACKEND_WS_HOST}/ws/pingpong/${path}?token=${Cookies.get('access')}${query}`;

async function findAddress({ room, isPractice }: FourWish) {
  if (room) return socketUrl(`match/${encodeURIComponent(room)}/`);
  if (!isPractice) return socketUrl('', `&game=four&${matchChoiceQuery()}`);
  const { style, arena, character } = getMatchChoice();
  const { ok, data } = await api<{ id: string; error?: string[] }>('matches', 'POST', {
    game: 'four',
    mode: 'computer',
    style,
    ...(arena && { arena }),
    ...(character && { characters: [character] }),
  });
  if (!ok || !data?.id) throw new Error(data?.error?.[0] ?? '');
  return socketUrl(`match/${data.id}/`);
}

/** Connects to a match for four, and follows it from the queue to the result. */
export default function useFour(wish: FourWish) {
  const [state, setState] = useState(start);
  const [socket, setSocket] = useState<WebSocket | null>(null);
  const [attempt, setAttempt] = useState(0);
  const { room, isPractice } = wish;

  useEffect(() => {
    let isCurrent = true;
    let opened: WebSocket | undefined;
    const receive = (message: any) => isCurrent && setState((old) => next(old, message));
    setState(start);
    setSocket(null);
    findAddress({ room, isPractice }).then(
      (url) => {
        if (!isCurrent) return;
        opened = new WebSocket(url);
        opened.onmessage = ({ data }) => {
          const { message } = JSON.parse(data);
          if (message.action !== 'update') receive(message);
        };
        opened.onclose = () => receive({ action: 'closed' });
        setSocket(opened);
      },
      (error: Error) => receive({ action: 'error', error: error.message }),
    );
    return () => {
      isCurrent = false;
      opened?.close();
    };
  }, [room, isPractice, attempt]);

  useEffect(() => {
    if (state.phase === 'found') playSound('found');
  }, [state.phase]);

  const socketRef = useRef(socket);
  socketRef.current = socket;
  const send = (action: string, details = {}) => {
    if (socketRef.current?.readyState === WebSocket.OPEN)
      socketRef.current.send(JSON.stringify({ action, ...details }));
  };

  return {
    ...state,
    socket,
    send,
    seat: state.players.find(({ user_id: id }) => id !== null && id === state.userId)?.seat ?? 1,
    restart: () => setAttempt((old) => old + 1),
  };
}

export type Four = ReturnType<typeof useFour>;
