'use client';

import { useEffect, useState } from 'react';
import { FaGoogle, FaGithub } from 'react-icons/fa';
import { Si42 } from 'react-icons/si';
import api from '@/lib/api';
import { t } from '@/lib/text';
import styles from './styles/authLayout.module.css';

const platforms = [
  { id: 'google', name: 'Google', Icon: FaGoogle },
  { id: 'github', name: 'GitHub', Icon: FaGithub },
  { id: '42', name: '42', Icon: Si42 },
];

/** The buttons of the other services. One stays disabled until its keys are set on the server. */
export default function SocialAuth() {
  const [ready, setReady] = useState<Record<string, boolean> | null>(null);

  useEffect(() => {
    api<Record<string, boolean>>('social').then(({ ok, data }) => ok && setReady(data));
  }, []);

  const missing = ready ? platforms.filter(({ id }) => !ready[id]) : [];

  return (
    <div>
      <div className={styles.social}>
        {platforms.map(({ id, name, Icon }) => (
          <button
            key={id}
            className="button quiet"
            type="button"
            disabled={!ready?.[id]}
            aria-label={t('auth.with', { platform: name })}
            onClick={() => {
              window.location.href = `${process.env.NEXT_PUBLIC_BACKEND_HOST}/api/social/${id}/redirect`;
            }}
          >
            <Icon aria-hidden />
          </button>
        ))}
      </div>
      {missing.length > 0 && (
        <p className={styles.missing}>
          {t('auth.notSetUp', { platforms: missing.map(({ name }) => name).join(t('auth.separator')) })}
        </p>
      )}
    </div>
  );
}
