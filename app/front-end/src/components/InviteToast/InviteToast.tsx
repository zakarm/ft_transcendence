import { toast } from 'react-toastify';
import Avatar from '@/components/Avatar/Avatar';
import api from '@/lib/api';
import { notificationText } from '@/lib/serverWords';
import { playSound } from '@/lib/sound';
import { t } from '@/lib/text';
import styles from './InviteToast.module.css';

interface Invitation {
  title: string;
  message: string;
  image_url: string;
}

const SECONDS = 20;

/** Tells whoever invited you, and takes the invitation out of your notifications. */
export const declineInvitation = (party: string) => api(`parties/${party}/decline`, 'POST');

/** A friend wants you in their party. It stays longer than other messages, because it asks something. */
export function showInvitation(party: string, invitation: Invitation, open: (link: string) => void) {
  const toastId = `party-${party}`;
  const answer = (join: boolean) => {
    toast.dismiss(toastId);
    if (join) open(`/game?party=${party}`);
    else declineInvitation(party);
  };
  const { title, message } = notificationText(invitation);
  playSound('found');
  toast(
    <div className={styles.invitation}>
      <Avatar src={invitation.image_url} />
      <div>
        <strong>{title}</strong>
        <p>{message}</p>
        <div className={styles.actions}>
          <button type="button" className="button small" onClick={() => answer(true)}>
            {t('lobby.join')}
          </button>
          <button type="button" className="button quiet small" onClick={() => answer(false)}>
            {t('lobby.decline')}
          </button>
        </div>
      </div>
    </div>,
    { toastId, icon: false, autoClose: SECONDS * 1000, closeOnClick: false },
  );
}
