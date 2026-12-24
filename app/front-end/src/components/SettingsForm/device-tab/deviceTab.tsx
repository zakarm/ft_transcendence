'use client';

import styles from '@/components/SettingsForm/Settings.module.css';
import { changeLanguage, languageIds, languages } from '@/lib/languages';
import { Preferences, setPreferences, usePreferences } from '@/lib/preferences';
import { playSound } from '@/lib/sound';
import { currentLanguage, t } from '@/lib/text';

/** Kept on this device and applied at once, so this tab has nothing to save. */
export default function DeviceTab() {
  const { sound, volume, music, musicVolume, motion } = usePreferences();
  const preview = () => playSound('select');

  return (
    <div className={`${styles.fields} ${styles.device}`}>
      <p className={styles.note}>{t('deviceSettings.note')}</p>
      <div className={styles.toggleRow}>
        <label htmlFor="language">{t('language.label')}</label>
        <select
          id="language"
          className={`text-input ${styles.control}`}
          value={currentLanguage()}
          onChange={(event) => changeLanguage(event.target.value)}
        >
          {languageIds.map((id) => (
            <option key={id} value={id} lang={id}>
              {languages[id].name}
            </option>
          ))}
        </select>
      </div>
      <div className={styles.toggleRow}>
        <div>
          <label htmlFor="sounds">{t('deviceSettings.sounds')}</label>
          <p>{t('deviceSettings.soundsNote')}</p>
        </div>
        <input
          id="sounds"
          type="checkbox"
          role="switch"
          className={styles.toggle}
          checked={sound}
          data-sound="none"
          onChange={() => {
            setPreferences({ sound: !sound });
            playSound('toggle');
          }}
        />
      </div>
      <div className={styles.toggleRow}>
        <label htmlFor="volume">{t('deviceSettings.volume')}</label>
        <input
          id="volume"
          type="range"
          className={`range ${styles.control}`}
          min={0}
          max={100}
          step={5}
          value={volume}
          disabled={!sound}
          onChange={(event) => setPreferences({ volume: Number(event.target.value) })}
          onPointerUp={preview}
          onKeyUp={preview}
        />
      </div>
      <div className={styles.toggleRow}>
        <div>
          <label htmlFor="music">{t('deviceSettings.music')}</label>
          <p>{t('deviceSettings.musicNote')}</p>
        </div>
        <input
          id="music"
          type="checkbox"
          role="switch"
          className={styles.toggle}
          checked={music}
          disabled={!sound}
          onChange={() => setPreferences({ music: !music })}
        />
      </div>
      <div className={styles.toggleRow}>
        <label htmlFor="music-volume">{t('deviceSettings.musicVolume')}</label>
        <input
          id="music-volume"
          type="range"
          className={`range ${styles.control}`}
          min={0}
          max={100}
          step={5}
          value={musicVolume}
          disabled={!sound || !music}
          onChange={(event) => setPreferences({ musicVolume: Number(event.target.value) })}
        />
      </div>
      <div className={styles.toggleRow}>
        <div>
          <label htmlFor="motion">{t('deviceSettings.motion')}</label>
          <p>{t('deviceSettings.motionNote')}</p>
        </div>
        <select
          id="motion"
          className={`text-input ${styles.control}`}
          value={motion}
          onChange={(event) => setPreferences({ motion: event.target.value as Preferences['motion'] })}
        >
          <option value="device">{t('deviceSettings.motionDevice')}</option>
          <option value="reduced">{t('deviceSettings.motionReduced')}</option>
          <option value="full">{t('deviceSettings.motionFull')}</option>
        </select>
      </div>
    </div>
  );
}
