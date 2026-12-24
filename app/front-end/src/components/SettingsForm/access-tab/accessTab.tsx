'use client';

import styles from '@/components/SettingsForm/Settings.module.css';
import { Preferences, TextSize, setPreferences, textSizes, usePreferences } from '@/lib/preferences';
import { t } from '@/lib/text';

/** For players who see little or nothing. Kept on this device and applied at once, like the sound and motion. */
export default function AccessTab() {
  const { contrast, textSize, ballGuide, sound } = usePreferences();

  return (
    <div className={`${styles.fields} ${styles.device}`}>
      <p className={styles.note}>{t('deviceSettings.note')}</p>
      <div className={styles.toggleRow}>
        <div>
          <label htmlFor="contrast">{t('access.settings.contrast')}</label>
          <p id="contrast-note">{t('access.settings.contrastNote')}</p>
        </div>
        <select
          id="contrast"
          aria-describedby="contrast-note"
          className={`text-input ${styles.control}`}
          value={contrast}
          onChange={(event) => setPreferences({ contrast: event.target.value as Preferences['contrast'] })}
        >
          <option value="device">{t('deviceSettings.motionDevice')}</option>
          <option value="high">{t('access.settings.contrastHigh')}</option>
          <option value="standard">{t('access.settings.contrastStandard')}</option>
        </select>
      </div>
      <div className={styles.toggleRow}>
        <div>
          <label htmlFor="text-size">{t('access.settings.textSize')}</label>
          <p id="text-size-note">{t('access.settings.textSizeNote')}</p>
        </div>
        <select
          id="text-size"
          aria-describedby="text-size-note"
          className={`text-input ${styles.control}`}
          value={textSize}
          onChange={(event) => setPreferences({ textSize: Number(event.target.value) as TextSize })}
        >
          {textSizes.map((size) => (
            <option key={size} value={size}>
              {t(`access.settings.size.${size}`)}
            </option>
          ))}
        </select>
      </div>
      <div className={styles.toggleRow}>
        <div>
          <label htmlFor="ball-guide">{t('access.settings.guide')}</label>
          <p id="ball-guide-note">{t(sound ? 'access.settings.guideNote' : 'access.settings.guideMuted')}</p>
        </div>
        <input
          id="ball-guide"
          type="checkbox"
          role="switch"
          aria-describedby="ball-guide-note"
          className={styles.toggle}
          checked={ballGuide}
          onChange={() => setPreferences({ ballGuide: !ballGuide })}
        />
      </div>
      <div className={styles.toggleRow}>
        <div>
          <h2 className={styles.rowTitle}>{t('access.settings.reader')}</h2>
          <p>{t('access.settings.readerNote')}</p>
        </div>
      </div>
    </div>
  );
}
