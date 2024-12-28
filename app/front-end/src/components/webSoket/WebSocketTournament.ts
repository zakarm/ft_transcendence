// Web_Socket.ts
'use client';
import { useEffect, useState } from 'react';
import type {
  TournamentData,
  TournamentData_Match,
  LocalTournamentProps,
  TournamentData_User,
  Tournament_User,
} from '@/lib/game/Tournament';
import { useRouter } from 'next/navigation';
import { toast } from 'react-toastify';
import useMatchMessages from '@/lib/game/messages';
import { t } from '@/lib/text';

const initialUser = {
  name: '',
  photoUrl: '',
  score: 0,
  status: true,
};

const initialMatch = {
  user1: { ...initialUser },
  user2: { ...initialUser },
};
const initialMatchFinal = {
  user1: { ...initialUser },
};

const initialRound = [{ ...initialMatch }, { ...initialMatch }];

const initialTournamentData = {
  TournamentName: '',
  difficulty: '0',
  side1: {
    index: 1,
    quarterfinals: [...initialRound],
    semifinals: [{ ...initialMatch }],
    finals: [{ ...initialMatchFinal }],
  },
  side2: {
    index: 2,
    quarterfinals: [...initialRound],
    semifinals: [{ ...initialMatch }],
    finals: [{ ...initialMatchFinal }],
  },
};
interface Player {
  name: string;
  imageUrl: string;
  stats: {
    win_games: number;
    lose_games: number;
    total_games: number;
    scores: number;
    total_minutes: number;
  };
  index: number;
  boxShadowsWinner: boolean;
}

const useWebSocketTournament = (url: string) => {
  const router = useRouter();
  const [filteredTournamentData, setFilteredTournamentData] = useState<TournamentData>(initialTournamentData);
  const [webSocket, setWebSocket] = useState<WebSocket | null>(null);
  const { handleMessage, setGameState, ...match } = useMatchMessages();
  const [winner, setWinner] = useState<Player>({
    name: '',
    imageUrl: '',
    stats: {
      win_games: 0,
      lose_games: 0,
      total_games: 0,
      scores: 0,
      total_minutes: 0,
    },
    index: 0,
    boxShadowsWinner: true,
  });
  useEffect(() => {
    const ws = new WebSocket(url);

    ws.onopen = () => {};

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      handleMessage(data.message);
      if (data.message.action === 'TournamentData') {
        setFilteredTournamentData((prevState: any) => ({
          ...prevState,
          TournamentName: data.message.tournamentdata.tournament_name,
          difficulty: data.message.tournamentdata.difficulty,
          side1: {
            ...prevState.side1,
            quarterfinals: [
              data.message.tournamentdata.quarter_final.match1 as TournamentData_Match,
              data.message.tournamentdata.quarter_final.match2 as TournamentData_Match,
            ],
            semifinals: [data.message.tournamentdata.semi_final.match1 as TournamentData_Match],
            finals: [
              {
                ...prevState.side1.finals[0],
                user1: data.message.tournamentdata.final.match1.user1 as TournamentData_User,
              },
            ],
          },
          side2: {
            ...prevState.side2,
            quarterfinals: [
              data.message.tournamentdata.quarter_final.match3 as TournamentData_Match,
              data.message.tournamentdata.quarter_final.match4 as TournamentData_Match,
            ],
            semifinals: [data.message.tournamentdata.semi_final.match2 as TournamentData_Match],
            finals: [
              {
                ...prevState.side2.finals[0],
                user1: data.message.tournamentdata.final.match1.user2 as TournamentData_User,
              },
            ],
          },
        }));
        setGameState('TournamentLobby');
      }

      if (data.message.action === 'winner') {
        setGameState('winnerpage');
        setWinner((prev: Player) => ({
          ...prev,
          name: data.message.winner.name,
          imageUrl: data.message.winner.imageUrl,
        }));
      }
      if (data.message.action === 'info') {
        router.push('/tournaments');
        toast.info(data.message.info);
      }
      if (data.message.action === 'remake') {
        router.push('/tournaments');
        toast.error(t('tournaments.reset'));
      }
    };

    ws.onclose = () => {
      // setWebSocket(null);
    };

    setWebSocket(ws);

    return () => {
      ws.close();
    };
  }, [url]);

  return { webSocket, ...match, filteredTournamentData, winner };
};

export default useWebSocketTournament;
