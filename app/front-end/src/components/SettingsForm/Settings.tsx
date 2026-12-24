'use client';

import { FormEvent, useEffect, useRef, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import Cookies from 'js-cookie';
import type { IconType } from 'react-icons';
import {
  FaLock,
  FaShieldHalved,
  FaTableTennisPaddleBall,
  FaUniversalAccess,
  FaUser,
  FaVolumeHigh,
} from 'react-icons/fa6';
import { toast } from 'react-toastify';
import Loader from '@/components/Loader/Loader';
import { useRefreshFrame } from '@/components/mainContainer';
import handleImageUpload from '@/components/UploadImageBase64ToCloudinary/uploadToCloudinary';
import api from '@/lib/api';
import { clearPageData } from '@/lib/pageData';
import { SettingsProps } from '@/lib/settings-types/gameSettingsTypes';
import { getInitialData, validateInput } from '@/lib/settingsUtils/utils';
import { t, type TextKey } from '@/lib/text';
import showErrors from '@/utils/showErrors';
import AccessTab from './access-tab/accessTab';
import AccountTab from './account-tab/accountTab';
import DeviceTab from './device-tab/deviceTab';
import { FormContext } from './form-components/formContext';
import GameTab from './GameTab/gameTab';
import PrivacyTab from './privacy-tab/privacyTab';
import ConfirmIdentity from './security-tab/confirmIdentity';
import SecurityTab from './security-tab/security';
import styles from './Settings.module.css';

type Values = SettingsProps['currentAccoutValues'];
type Tab = 'account' | 'security' | 'table' | 'device' | 'access' | 'privacy';

const tabs: { id: Tab; name: TextKey; icon: IconType }[] = [
  { id: 'account', name: 'settings.account', icon: FaUser },
  { id: 'security', name: 'settings.security', icon: FaShieldHalved },
  { id: 'table', name: 'settings.table', icon: FaTableTennisPaddleBall },
  { id: 'device', name: 'deviceSettings.title', icon: FaVolumeHigh },
  { id: 'access', name: 'access.settings.title', icon: FaUniversalAccess },
  { id: 'privacy', name: 'privacy.title', icon: FaLock },
];

/** The tabs whose changes wait for "Save changes". The others work at once. */
const saved: Tab[] = ['account', 'security', 'table'];

/** What can be saved as nothing. The rest keeps its old value when it is emptied. */
const canBeEmpty = ['city', 'quote', 'intro'];

const colors = ['table_color', 'ball_color', 'paddle_color'];

const changed = (before: Values, now: Values) =>
  Object.fromEntries(
    Object.entries(now).filter(([key, value]) => value !== before[key] && (value !== '' || canBeEmpty.includes(key))),
  );

const middle = (element: HTMLElement) => {
  const { left, width } = element.getBoundingClientRect();
  return left + width / 2;
};

export default function Settings() {
  const router = useRouter();
  const address = useSearchParams();
  const refreshFrame = useRefreshFrame();
  const menu = useRef<HTMLElement>(null);
  const [before, setBefore] = useState<Values>({});
  const [now, setNow] = useState<Values>({});
  const [isConfirming, setIsConfirming] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  // The fields start again from their old values after an undo
  const [round, setRound] = useState(0);

  const tab = tabs.find(({ id }) => id === address.get('tab')) ?? tabs[0];
  const changes = changed(before, now);
  const isChanged = Object.keys(changes).length > 0;

  const load = () => getInitialData({ setOldAccountValues: setBefore, setCurrentAccoutValues: setNow });
  useEffect(() => {
    load();
  }, []);

  // On a phone the row of tabs is wider than the screen
  useEffect(() => {
    const open = menu.current?.querySelector<HTMLElement>('[aria-pressed="true"]');
    if (menu.current && open) menu.current.scrollLeft += middle(open) - middle(menu.current);
  }, [tab.id]);

  /* The new name and picture show in many places */
  const showEverywhere = () => {
    clearPageData();
    refreshFrame();
  };

  /* Resolves to false when nothing was saved. "proof" is the password or the 2FA code, for changes that need one. */
  const save = async (proof?: Record<string, string>) => {
    let values = changes;
    if (typeof values.image_url === 'string' && values.image_url.startsWith('data:')) {
      const image_url = await handleImageUpload(values.image_url);
      if (!image_url) {
        toast.error(t('settings.pictureFailed'));
        return false;
      }
      // After a refused save, the picture is already uploaded
      setNow((current) => ({ ...current, image_url }));
      values = { ...values, image_url };
    }
    const { ok, data } = await api('game-settings', 'PUT', { ...values, ...proof });
    if (!ok) {
      if (data) showErrors(data);
      else toast.error(t('settings.saveFailed'));
      return false;
    }
    toast.success(t('settings.saved'));
    const kept = { ...now, ...values, new_password: '', repeat_password: '' };
    setBefore(kept);
    setNow(kept);
    colors.filter((key) => key in values).forEach((key) => Cookies.set(key, values[key] as string));
    showEverywhere();
    return true;
  };

  /* The server asks for the password, or for a code when 2FA is on, before it changes how someone signs in.
     Accounts made through 42, Google or GitHub have no password. */
  const needsProof =
    ['new_password', 'email', 'is_2fa_enabled'].some((key) => key in changes) &&
    Boolean(before.is_2fa_enabled || before.is_local);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    // The windows over this page have forms of their own
    if (event.target !== event.currentTarget || !validateInput(now, before)) return;
    if (needsProof) {
      setIsConfirming(true);
      return;
    }
    setIsSaving(true);
    await save();
    setIsSaving(false);
  };

  return (
    <div className="page">
      <h1 className="page-title in-bar">{t('settings.title')}</h1>
      <div className={styles.layout}>
        <nav ref={menu} className={styles.menu} aria-label={t('settings.title')}>
          {tabs.map(({ id, name, icon: Icon }) => (
            <button
              key={id}
              type="button"
              aria-pressed={id === tab.id}
              onClick={() => router.replace(id === 'account' ? '/settings' : `/settings?tab=${id}`, { scroll: false })}
            >
              <Icon aria-hidden />
              {t(name)}
            </button>
          ))}
        </nav>
        <form className={`panel ${styles.form}`} onSubmit={submit} noValidate>
          <h2 className="panel-title">{t(tab.name)}</h2>
          <FormContext.Provider
            key={round}
            value={{
              currentAccoutValues: now,
              oldAccountValues: before,
              updateField: (key, value) => setNow((current) => ({ ...current, [key]: value })),
              setOldAccountValues: setBefore,
              setCurrentAccoutValues: setNow,
            }}
          >
            {Object.keys(before).length === 0 ? (
              <Loader label={t('settings.loading')} />
            ) : (
              <>
                {tab.id === 'account' && <AccountTab />}
                {tab.id === 'security' && <SecurityTab />}
                {tab.id === 'table' && <GameTab />}
                {tab.id === 'device' && <DeviceTab />}
                {tab.id === 'access' && <AccessTab />}
                {tab.id === 'privacy' && (
                  <PrivacyTab
                    onAnonymized={() => {
                      showEverywhere();
                      load();
                    }}
                  />
                )}
              </>
            )}
          </FormContext.Provider>
          {saved.includes(tab.id) && (
            <div className={styles.footer}>
              <button type="submit" className="button" disabled={!isChanged || isSaving}>
                {t('settings.saveChanges')}
              </button>
              <button
                type="button"
                className="button quiet"
                disabled={!isChanged || isSaving}
                onClick={() => {
                  setNow(before);
                  setRound(round + 1);
                }}
              >
                {t('settings.undo')}
              </button>
            </div>
          )}
        </form>
      </div>
      {isConfirming && (
        <ConfirmIdentity
          kind={before.is_2fa_enabled ? 'code' : 'password'}
          onConfirm={save}
          onClose={() => setIsConfirming(false)}
        />
      )}
    </div>
  );
}
