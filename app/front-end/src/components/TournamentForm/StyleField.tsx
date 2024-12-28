import { useState } from 'react';
import { Style, styleText, styles } from '@/lib/game/arsenal';
import { t } from '@/lib/text';

/* Whether the matches of a tournament have attacks, orbs and arena rules. */
export default function StyleField({ onChange }: { onChange: (style: Style) => void }) {
  const [style, setStyle] = useState<Style>('arcade');
  return (
    <div className="field">
      <label htmlFor="tournament-style">{t('matchChoice.style')}</label>
      <select
        id="tournament-style"
        className="text-input"
        value={style}
        onChange={(event) => {
          const next = event.target.value as Style;
          setStyle(next);
          onChange(next);
        }}
      >
        {styles.map((id) => (
          <option key={id} value={id}>
            {styleText(id).name}
          </option>
        ))}
      </select>
      <small>{styleText(style).text}</small>
    </div>
  );
}
