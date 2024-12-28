'use client';

import { IoVolumeHigh, IoVolumeMute } from 'react-icons/io5';
import { setPreferences, usePreferences } from '@/lib/preferences';
import { playSound } from '@/lib/sound';
import { t } from '@/lib/text';

interface Props {
  className?: string;
  iconClassName?: string;
  /** Shows "Sound on" or "Sound off" beside the icon. */
  labelClassName?: string;
}

/** Mutes the sounds or turns them back on. */
export default function SoundToggle({ className = 'icon-button', iconClassName, labelClassName }: Props) {
  const { sound } = usePreferences();
  const Icon = sound ? IoVolumeHigh : IoVolumeMute;
  const action = t(sound ? 'sound.mute' : 'sound.unmute');

  return (
    <button
      type="button"
      className={className}
      // Words beside the icon already say it
      aria-label={labelClassName ? undefined : action}
      title={labelClassName ? undefined : action}
      data-sound="none"
      onClick={() => {
        setPreferences({ sound: !sound });
        playSound('toggle');
      }}
    >
      <Icon className={iconClassName} aria-hidden />
      {labelClassName && <span className={labelClassName}>{t(sound ? 'sound.on' : 'sound.off')}</span>}
    </button>
  );
}
