import React, { useEffect, useRef, useState } from 'react';
import { IoColorPalette } from 'react-icons/io5';
import { toast } from 'react-toastify';
import { TableColors, defaultColors, tableViews } from '@/lib/game/tableView';
import { usePreferences, contrastIsHigh } from '@/lib/preferences';
import { t } from '@/lib/text';
import { saveTable } from '@/lib/game/tableSettings';
import styles from './TableControls.module.css';

interface Props {
  game?: keyof typeof words;
  colors: TableColors;
  onColors: (colors: TableColors) => void;
  onView: (view: string) => void;
  /* Online matches save the view with the account; local ones keep their own */
  saveView?: boolean;
  /* Arenas other than the court have a table of their own */
  hasTableColor?: boolean;
}

const colorKeys = ['table_color', 'ball_color', 'paddle_color'] as const;
const words = {
  pong: { adjust: 'table.adjust', table_color: 'table.table', ball_color: 'table.ball', paddle_color: 'table.paddles' },
  hockey: {
    adjust: 'hockey.adjust',
    table_color: 'hockey.ice',
    ball_color: 'hockey.puck',
    paddle_color: 'hockey.mallet',
  },
} as const;

const viewNames = Object.keys(tableViews) as (keyof typeof tableViews)[];

const TableControls: React.FC<Props> = ({
  game = 'pong',
  colors,
  onColors,
  onView,
  saveView = false,
  hasTableColor = true,
}: Props) => {
  const [open, setOpen] = useState<boolean>(false);
  // Drawn again when the choice changes
  usePreferences();
  const hasOwnColors = !contrastIsHigh();
  const rootRef = useRef<HTMLDivElement>(null);
  const pending = useRef<Parameters<typeof saveTable>[0]>({});
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  const flush = () => {
    clearTimeout(timer.current);
    const changes = pending.current;
    pending.current = {};
    if (Object.keys(changes).length > 0) {
      saveTable(changes).catch(() => toast.error(t('table.saveFailed')));
    }
  };

  // A color picker reports every shade on the way, so wait for the player to settle
  const save = (changes: Parameters<typeof saveTable>[0]) => {
    pending.current = { ...pending.current, ...changes };
    clearTimeout(timer.current);
    timer.current = setTimeout(flush, 600);
  };

  useEffect(() => {
    const root = rootRef.current;
    // Keys pressed in this panel must not move a paddle or pause the match
    const keep = (event: KeyboardEvent) => {
      if (event.type === 'keydown' || event.code === 'Space') event.stopPropagation();
    };
    root?.addEventListener('keydown', keep);
    root?.addEventListener('keyup', keep);
    return () => {
      root?.removeEventListener('keydown', keep);
      root?.removeEventListener('keyup', keep);
      flush();
    };
  }, []);

  // After a mouse click, give the keyboard back to the game
  const release = (event: React.MouseEvent<HTMLButtonElement>) => {
    if (event.detail > 0) event.currentTarget.blur();
  };

  const changeColors = (changes: Partial<TableColors>) => {
    onColors({ ...colors, ...changes });
    save(changes);
  };

  return (
    <div className={styles.controls} ref={rootRef}>
      {open && (
        <div className={styles.menu} id="table-controls">
          <div className={styles.views} role="group" aria-label={t('settings.camera')}>
            {viewNames.map((name) => (
              <button
                key={name}
                type="button"
                className="button quiet small"
                onClick={(event) => {
                  release(event);
                  onView(tableViews[name]);
                  if (saveView) save({ current_table_view: tableViews[name] });
                }}
              >
                {t(`camera.${name}`)}
              </button>
            ))}
          </div>
          {hasOwnColors && (
            <>
              <div className={styles.colors}>
                {colorKeys
                  .filter((key) => hasTableColor || key !== 'table_color')
                  .map((key) => (
                    <label key={key}>
                      <input
                        type="color"
                        value={colors[key]}
                        onChange={(event) => changeColors({ [key]: event.target.value })}
                      />
                      {t(words[game][key])}
                    </label>
                  ))}
              </div>
              <button
                type="button"
                className="button quiet small"
                onClick={(event) => {
                  release(event);
                  changeColors(defaultColors);
                }}
              >
                {t('settings.defaultColors')}
              </button>
            </>
          )}
          {game === 'pong' && <p className={styles.hint}>{t('table.hint')}</p>}
        </div>
      )}
      <button
        type="button"
        className="button quiet small"
        aria-expanded={open}
        aria-controls="table-controls"
        onClick={(event) => {
          release(event);
          setOpen(!open);
        }}
      >
        <IoColorPalette aria-hidden="true" />
        <span className={styles.label}>{t(words[game].adjust)}</span>
      </button>
    </div>
  );
};

export default TableControls;
