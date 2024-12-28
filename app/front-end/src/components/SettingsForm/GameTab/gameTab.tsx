import styles from '@/components/SettingsForm/Settings.module.css';
import React, { useContext, useEffect, useState } from 'react';
import { FormContext, SettingsProps } from '../form-components/formContext';
import { GetColorInput, GetListInput, GetInputRange, Props } from '../form-components/input';
import GameContainer from '@/components/PongGame/GameContainer';
import { defaultColors, tableViews } from '@/lib/game/tableView';
import Cookies from 'js-cookie';
import { t } from '@/lib/text';

function GenerateInputFields() {
  const { updateField, currentAccoutValues, oldAccountValues } = useContext<SettingsProps>(FormContext);
  const [isDisabled, setIsDisabled] = useState<boolean>(false);

  const inputProps = [
    {
      inputId: 'table_color',
      labelText: t('settings.tableColor'),
      value: currentAccoutValues['table_color'],
    },
    {
      inputId: 'ball_color',
      labelText: t('settings.ballColor'),
      value: currentAccoutValues['ball_color'],
    },
    {
      inputId: 'paddle_color',
      labelText: t('settings.paddleColor'),
      value: currentAccoutValues['paddle_color'],
    },
    {
      inputId: 'table_position',
      labelText: t('settings.camera'),
      opt: ['default', 'horizantal', 'vertical'],
    },
  ];

  return (
    <>
      {inputProps.slice(0, 3).map(({ inputId, labelText, value }: Props) => (
        <GetColorInput
          key={inputId}
          inputType="color"
          inputId={inputId}
          labelText={labelText}
          value={value as string}
        />
      ))}
      <GetListInput
        labelText={inputProps[3].labelText}
        id={inputProps[3].inputId}
        opt={inputProps[3].opt}
        choosenPosition={currentAccoutValues['table_position'] as string}
      />
      <GetInputRange />
      <div className={styles.presets}>
        <button
          type="button"
          disabled={isDisabled}
          className="button quiet"
          onClick={() => {
            setIsDisabled(true);
            setTimeout(() => setIsDisabled(false), 3000);
            updateField(inputProps[0].inputId, '#161625');
            updateField(inputProps[1].inputId, '#ffffff');
            updateField(inputProps[2].inputId, '#ff4655');
          }}
        >
          {t('settings.defaultColors')}
        </button>
        <button
          type="button"
          disabled={isDisabled}
          className="button quiet"
          onClick={() => {
            setIsDisabled(true);
            setTimeout(() => setIsDisabled(false), 3000);
            updateField(
              inputProps[0].inputId,
              (Cookies.get(inputProps[0].inputId) as string) ?? oldAccountValues[inputProps[0].inputId],
            );
            updateField(
              inputProps[1].inputId,
              (Cookies.get(inputProps[1].inputId) as string) ?? oldAccountValues[inputProps[1].inputId],
            );
            updateField(
              inputProps[2].inputId,
              (Cookies.get(inputProps[2].inputId) as string) ?? oldAccountValues[inputProps[2].inputId],
            );
          }}
        >
          {t('settings.savedColors')}
        </button>
      </div>
    </>
  );
}

function GameTab() {
  const { updateField, currentAccoutValues } = useContext<SettingsProps>(FormContext);

  useEffect(() => {
    const pos = currentAccoutValues['table_position'] as string;
    const view = pos === 'default' ? 'pos_default' : pos === 'horizantal' ? 'pos_horizantal' : 'pos_vertical';
    let pos_v = Cookies.get(view) as string;
    if (!pos_v) {
      Cookies.set('pos_default', '6,8,0');
      Cookies.set('pos_horizantal', '0,10,0');
      Cookies.set('pos_vertical', '1,10,0');
      pos_v = Cookies.get(view) as string;
    }
    updateField('current_table_view', pos_v);
  }, [currentAccoutValues['table_position']]);

  const view = (currentAccoutValues['current_table_view'] as string) ?? '';

  return (
    <>
      <div className={styles.preview}>
        <GameContainer
          colors={{
            table_color: (currentAccoutValues['table_color'] as string) || defaultColors.table_color,
            ball_color: (currentAccoutValues['ball_color'] as string) || defaultColors.ball_color,
            paddle_color: (currentAccoutValues['paddle_color'] as string) || defaultColors.paddle_color,
          }}
          view={view.includes(',') ? view : tableViews.default}
        />
      </div>
      <div className={styles.fields}>
        <GenerateInputFields />
      </div>
    </>
  );
}

export default GameTab;
