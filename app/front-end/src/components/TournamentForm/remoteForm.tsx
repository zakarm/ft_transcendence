'use client';

import styles from './form.module.css';
import React, { ChangeEvent } from 'react';
import { useState } from 'react';
import { toast } from 'react-toastify';
import showErrors from '@/utils/showErrors';
import handleImageUpload from '../UploadImageBase64ToCloudinary/uploadToCloudinary';
import Cookies from 'js-cookie';
import StyleField from './StyleField';
import { IoImageOutline } from 'react-icons/io5';
import { t } from '@/lib/text';

interface InputEventProps {
  e: ChangeEvent<HTMLInputElement>;
}

interface Props {
  inputType?: string;
  placeholder?: string;
  inputId?: string;
  labelText?: string;
  inputLength?: number;
  index?: number;
  handleChange?: (e: InputEventProps | string, i: number) => void;
}

interface InputValuesProps {
  [key: string]: string;
}

function GetInput({
  inputType = 'text',
  placeholder = '',
  inputId = '',
  labelText = '',
  handleChange,
  inputLength,
  index = 0,
}: Props) {
  const handleInputChange = (e: ChangeEvent<HTMLInputElement>) => {
    if (handleChange) {
      handleChange({ e }, index!);
    }
  };

  return (
    <div className="field">
      <label htmlFor={inputId}>{labelText}</label>
      <input
        type={inputType}
        placeholder={placeholder}
        className="text-input"
        id={inputId}
        maxLength={inputLength}
        onChange={handleInputChange}
        autoComplete="off"
        required
      />
    </div>
  );
}

function GetImageInput({ handleChange = () => {}, index = 0 }: Props) {
  const [imageName, setImageName] = useState<string>('');

  const handleInputChange = (e: ChangeEvent<HTMLInputElement>) => {
    const reader = new FileReader();
    const files: FileList | null = e.target.files;

    setImageName(e.target.value); // used to display name of uploaded image
    if (files && files.length > 0) {
      const reader = new FileReader();
      const validImageTypes = [
        'image/gif',
        'image/jpeg',
        'image/png',
        'image/webp',
        'image/svg',
        'image/jpg',
        'image/webp',
      ];

      if (validImageTypes.includes(files[0].type)) {
        reader.readAsDataURL(files[0]);
        reader.onloadend = async () => {
          if (reader.result && typeof reader.result === 'string') {
            if (handleChange) handleChange(reader.result, index);
          }
        };
      } else {
        toast.warn(t('field.image'));
      }
    }
  };

  const fileName = imageName.split('\\').pop();

  return (
    <div className="field">
      <span>{t('tournaments.cover')}</span>
      <label className={`text-input ${styles.file}`} htmlFor="imageInput">
        <span className="truncate">{fileName || t('tournaments.chooseCover')}</span>
        <IoImageOutline aria-hidden />
      </label>
      <input
        type="file"
        accept="image/*"
        className="visually-hidden"
        id="imageInput"
        onChange={(e: ChangeEvent<HTMLInputElement>) => handleInputChange(e)}
      />
    </div>
  );
}

function InputRange({ handleChange = () => {}, index = 0 }: Props) {
  const handleRangeChange = (e: ChangeEvent<HTMLInputElement>) => {
    handleChange({ e }, index);
  };

  return (
    <div className="field">
      <label htmlFor="myRange">{t('ballSpeed.label')}</label>
      <input type="range" min="0" max="2" step="1" className="range" onChange={handleRangeChange} id="myRange" />
      <div className="range-labels">
        <span>{t('ballSpeed.slow')}</span>
        <span>{t('ballSpeed.medium')}</span>
        <span>{t('ballSpeed.fast')}</span>
      </div>
    </div>
  );
}

function RenderInputFields({ handleChange = () => {} }: Props) {
  return (
    <>
      <GetInput
        inputType="text"
        inputId="Tournament_name"
        labelText={t('field.tournament_name')}
        inputLength={30}
        index={1}
        handleChange={(e: InputEventProps | string) => handleChange(e, 0)}
      ></GetInput>
      <GetImageInput handleChange={(e: InputEventProps | string) => handleChange(e, 1)} index={1}></GetImageInput>
      <InputRange handleChange={(e: InputEventProps | string) => handleChange(e, 2)} index={2}></InputRange>
      <StyleField onChange={(style) => handleChange(style, 3)} />
    </>
  );
}

function RemoteTournamentForm({ onCreated }: { onCreated: () => void }) {
  const [isBusy, setIsBusy] = useState(false);
  const [currentValues, setCurrentValues] = useState<string[]>(['', '', '', '']);

  const ValuesToPost: InputValuesProps = {
    tournament_name: '',
    tournament_image: '',
    game_difficulty: '1',
    style: 'arcade',
  };

  const handleChange = (e: InputEventProps | string, i: number) => {
    const newValues = [...currentValues];

    typeof e === 'string' ? (newValues[i] = e) : (newValues[i] = e.e.target.value);
    setCurrentValues(newValues);
  };

  const formValidation: () => Promise<boolean> = async () => {
    let i: number = 0;
    let isChanged: boolean = false;
    for (const [key, value] of Object.entries(ValuesToPost)) {
      if (currentValues[i] && currentValues[i] !== '' && currentValues[i] !== value) {
        if (key === 'tournament_image') {
          const imageURL: string | null = await handleImageUpload(currentValues[i]);
          // Without an upload the tournament gets the default image
          imageURL !== null ? (ValuesToPost[key] = imageURL) : toast.error(t('tournaments.coverFailed'));
        } else ValuesToPost[key] = currentValues[i];
        isChanged = true;
      }
      i++;
    }
    return isChanged;
  };

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setIsBusy(true);
    const isValid: boolean = await formValidation();
    if (!isValid) return setIsBusy(false);

    const access = Cookies.get('access');
    try {
      const csrftoken = Cookies.get('csrftoken') || '';
      const response = await fetch(`${process.env.NEXT_PUBLIC_BACKEND_HOST}/api/create-tournament`, {
        method: 'POST',
        headers: {
          'content-type': 'application/json',
          Authorization: `Bearer ${access}`,
          'X-CSRFToken': csrftoken,
        },
        body: JSON.stringify(ValuesToPost),
      });
      const data: Record<string, string> = await response.json();
      if (response.ok) {
        toast.success(t('tournaments.created'));
        onCreated();
      } else {
        showErrors(data);
      }
    } catch (error) {
      toast.error(t('tournaments.createFailed'));
    }
    setIsBusy(false);
  };

  return (
    <form className={styles.form} onSubmit={(e: React.FormEvent<HTMLFormElement>) => handleSubmit(e)}>
      <RenderInputFields handleChange={handleChange} />
      <button type="submit" className="button" disabled={isBusy}>
        {isBusy ? t('tournaments.creating') : t('tournaments.create')}
      </button>
    </form>
  );
}

export { RemoteTournamentForm, InputRange };
