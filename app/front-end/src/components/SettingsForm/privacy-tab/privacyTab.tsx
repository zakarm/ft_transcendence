'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import Cookies from 'js-cookie';
import { toast } from 'react-toastify';
import styles from '@/components/SettingsForm/Settings.module.css';
import Loader from '@/components/Loader/Loader';
import api from '@/lib/api';
import { clearDeviceData } from '@/lib/deviceData';
import usePageData from '@/lib/pageData';
import { t } from '@/lib/text';
import { serverUnreachable } from '@/utils/notify';
import showErrors from '@/utils/showErrors';
import ConfirmIdentity, { Proof, ProofKind } from '../security-tab/confirmIdentity';

type Action = 'export' | 'anonymize' | 'delete';

function saveFile(data: unknown, name: string) {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }));
  link.download = name;
  link.click();
  URL.revokeObjectURL(link.href);
}

/** Goes through the front end's own server, which also deletes the uploaded pictures. */
async function change(action: Action, proof: Proof) {
  try {
    const response = await fetch('/api/player-data', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${Cookies.get('access')}` },
      body: JSON.stringify({ action, ...proof }),
    });
    return { ok: response.ok, data: await response.json() };
  } catch (error) {
    return { ok: false, data: null };
  }
}

interface Props {
  /** Loads the settings again after the player was anonymized. */
  onAnonymized: () => void;
}

/** What players can do with their own data. Everything here happens at once, so this tab has nothing to save. */
export default function PrivacyTab({ onAnonymized }: Props) {
  const router = useRouter();
  const { data: account, failed, reload } = usePageData<{ username: string; proof: ProofKind }>('account/privacy');
  const [asking, setAsking] = useState<Action | null>(null);

  if (failed) return <p className={styles.note}>{t('privacy.loadFailed')}</p>;
  if (!account) return <Loader label={t('privacy.loading')} />;

  const download = async (proof: Proof) => {
    const { ok, data } = await api('account/export', 'POST', proof);
    if (ok) saveFile(data, `${account.username}.json`);
    else if (data) showErrors(data);
    else serverUnreachable();
    return ok;
  };

  const run = async (action: Action, proof: Proof) => {
    if (action === 'export') return download(proof);
    const { ok, data } = await change(action, proof);
    if (!ok) {
      if (data) showErrors(data);
      else serverUnreachable();
      return false;
    }
    if (!data.picturesDeleted) toast.warn(t('privacy.picturesLeft'));
    if (action === 'delete') {
      clearDeviceData({ signOut: true });
      router.push('/');
      toast.success(t('privacy.delete.done'));
    } else {
      toast.success(t('privacy.anonymize.done'));
      onAnonymized();
      reload();
    }
    return true;
  };

  // With nothing to type, a file can be downloaded straight away
  const start = (action: Action) => (action === 'export' && !account.proof ? download({}) : setAsking(action));

  const rows: Action[] = ['export', 'anonymize', 'delete'];

  return (
    <div className={`${styles.fields} ${styles.device}`}>
      <p className={styles.note}>{t('privacy.note')}</p>
      {rows.map((action) => (
        <div key={action} className={styles.toggleRow}>
          <div>
            <h2 className={styles.rowTitle}>{t(`privacy.${action}.title`)}</h2>
            <p>{t(`privacy.${action}.note`)}</p>
          </div>
          <button
            type="button"
            className={`button ${styles.rowButton} ${action === 'delete' ? '' : 'quiet'}`}
            onClick={() => start(action)}
          >
            {t(`privacy.${action}.button`)}
          </button>
        </div>
      ))}
      <div className={styles.toggleRow}>
        <div>
          <h2 className={styles.rowTitle}>{t('privacy.device.title')}</h2>
          <p>{t('privacy.device.note')}</p>
        </div>
        <button
          type="button"
          className={`button quiet ${styles.rowButton}`}
          onClick={() => {
            clearDeviceData();
            toast.success(t('privacy.device.done'));
          }}
        >
          {t('privacy.device.button')}
        </button>
      </div>
      {asking && (
        <ConfirmIdentity
          kind={account.proof}
          title={t(`privacy.${asking}.title`)}
          button={t(`privacy.${asking}.confirm`)}
          username={asking === 'delete' ? account.username : undefined}
          onConfirm={(proof) => run(asking, proof)}
          onClose={() => setAsking(null)}
        >
          {asking !== 'export' && <p>{t(`privacy.${asking}.warning`)}</p>}
        </ConfirmIdentity>
      )}
    </div>
  );
}
