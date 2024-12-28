'use client';

import React from 'react';
import Bracket from '@/components/TournamentLobby/Bracket';
import { TournamentData } from '@/lib/game/Tournament';

const TournamentLobby: React.FC<TournamentData> = (data: TournamentData) => <Bracket {...data} />;

export default TournamentLobby;
