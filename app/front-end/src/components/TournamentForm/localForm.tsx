'use client';

import React, { useState, ChangeEvent, FormEvent } from 'react';
import styles from './form.module.css';
import { toast } from 'react-toastify';
import getFormattedDateTime from '@/utils/getFormattedDateTime';
import StyleField from './StyleField';
import { LocalTournamentProps } from '@/lib/game/Tournament';
import { t } from '@/lib/text';

interface getInputProps {
  type: string;
  id: string;
  label: string;
  updatePlayersList: (key: string, val: string) => void;
  inputLength?: number;
}

function InputRange({ id, updatePlayersList }: { id: string; updatePlayersList: (key: string, val: string) => void }) {
  return (
    <div className="field">
      <label htmlFor="myRange">{t('ballSpeed.label')}</label>
      <input
        type="range"
        min="0"
        max="2"
        step="1"
        className="range"
        onChange={(e: ChangeEvent<HTMLInputElement>) => updatePlayersList(id, e.target.value)}
        id="myRange"
      />
      <div className="range-labels">
        <span>{t('ballSpeed.slow')}</span>
        <span>{t('ballSpeed.medium')}</span>
        <span>{t('ballSpeed.fast')}</span>
      </div>
    </div>
  );
}

function GetInput({ type, id, label, updatePlayersList, inputLength = 20 }: getInputProps) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input
        type={type}
        id={id}
        className="text-input"
        maxLength={inputLength}
        onChange={(e: ChangeEvent<HTMLInputElement>) => updatePlayersList(id, e.target.value)}
        onKeyDown={(e) => {
          !/^([\w ]|\w{2,})$/.test(e.key) && e.preventDefault();
        }}
        required
      />
    </div>
  );
}

function LocalTournamentForm({ onCreated }: { onCreated: () => void }) {
  const [players, setPlayers] = useState<LocalTournamentProps>({
    tournament_name: '',
    tournamentImage: '/assets/images/art/local.jpg',
    player_1: '',
    player_2: '',
    player_3: '',
    player_4: '',
    player_5: '',
    player_6: '',
    player_7: '',
    player_8: '',
    difficulty: '1',
    style: 'arcade',
    date: '',
    Participants: 8,
    data: {
      quatre_final: {
        match1: {
          user1: { name: '', photoUrl: '/assets/images/players/player-1.jpg', score: 0, status: true },
          user2: { name: '', photoUrl: '/assets/images/players/player-2.jpg', score: 0, status: true },
        },
        match2: {
          user1: { name: '', photoUrl: '/assets/images/players/player-3.jpg', score: 0, status: true },
          user2: { name: '', photoUrl: '/assets/images/players/player-4.jpg', score: 0, status: true },
        },
        match3: {
          user1: { name: '', photoUrl: '/assets/images/players/player-5.jpg', score: 0, status: true },
          user2: { name: '', photoUrl: '/assets/images/players/player-6.jpg', score: 0, status: true },
        },
        match4: {
          user1: { name: '', photoUrl: '/assets/images/players/player-7.jpg', score: 0, status: true },
          user2: { name: '', photoUrl: '/assets/images/players/player-8.jpg', score: 0, status: true },
        },
      },
      semi_final: {
        match1: {
          user1: { name: '', photoUrl: '', score: 0, status: true },
          user2: { name: '', photoUrl: '', score: 0, status: true },
        },
        match2: {
          user1: { name: '', photoUrl: '', score: 0, status: true },
          user2: { name: '', photoUrl: '', score: 0, status: true },
        },
      },
      final: {
        match1: {
          user1: { name: '', photoUrl: '', score: 0, status: true },
          user2: { name: '', photoUrl: '', score: 0, status: true },
        },
      },
    },
  });

  const isPlayerNameDuplicate: () => boolean = () => {
    const playersName = Object.entries(players).filter(([key]) => /^player_\d+$/.test(key));

    for (const i in playersName) {
      if (playersName[i]) {
        const [key0, value0] = playersName[i];
        for (const k in playersName) {
          if (playersName[k]) {
            const [key1, value1] = playersName[k];
            if (value1 && value0 && key0 !== key1 && value0 === value1) {
              toast.error(t('tournaments.sameName', { one: Number(key0.slice(7)), two: Number(key1.slice(7)) }));
              return false;
            }
          }
        }
        if (value0.length < 3) {
          toast.error(t('tournaments.shortName', { number: Number(key0.slice(7)) }));
          return false;
        }
      }
    }
    return true;
  };

  const handleSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();

    if (!isPlayerNameDuplicate()) {
      return;
    }
    const data = localStorage.getItem('tournaments');
    let tournaments: LocalTournamentProps[] = [];

    if (data) {
      try {
        tournaments = JSON.parse(data);
      } catch (error) {
        toast.error(t('tournaments.unreadable'));
        return;
      }
    }
    if (tournaments.length >= 5) {
      toast.error(t('tournaments.tooMany'));
      return;
    }
    for (const key in tournaments) {
      if (tournaments[key].tournament_name === players['tournament_name']) {
        toast.error(t('tournaments.nameTaken'));
        return;
      }
    }
    players['date'] = getFormattedDateTime();
    tournaments.push(players);
    localStorage.setItem('tournaments', JSON.stringify(tournaments));
    toast.success(t('tournaments.ready', { name: players['tournament_name'] }));
    onCreated();
  };

  const updatePlayersList: (key: string, val: string) => void = (key: string, val: string) => {
    if ((key.match(/player_\d+/) || key.match(/tournament_name|difficulty|style/)) && typeof val === 'string') {
      setPlayers((prevPlayers) => ({
        ...prevPlayers,
        [key]: val,
      }));
    }
  };
  const inputData = [
    {
      type: 'text',
      id: 'tournament_name',
      label: t('field.tournament_name'),
    },
    ...Array.from({ length: 8 }, (_, i) => ({
      type: 'text',
      id: `player_${i + 1}`,
      label: t('common.playerNumber', { number: i + 1 }),
    })),
  ];

  return (
    <form className={styles.form} onSubmit={handleSubmit}>
      <GetInput {...inputData[0]} inputLength={30} updatePlayersList={updatePlayersList} />
      <InputRange id="difficulty" updatePlayersList={updatePlayersList} />
      <StyleField onChange={(style) => updatePlayersList('style', style)} />
      <div className={styles.players}>
        {inputData.slice(1).map((elem) => (
          <GetInput key={elem.id} {...elem} inputLength={20} updatePlayersList={updatePlayersList} />
        ))}
      </div>
      <button className="button" type="submit">
        {t('tournaments.create')}
      </button>
    </form>
  );
}

export { LocalTournamentForm };
