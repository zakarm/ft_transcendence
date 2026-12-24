import { IoClose } from 'react-icons/io5';
import styles from './styles/notification.module.css';
import { useRouter } from 'next/navigation';
import Cookies from 'js-cookie';
import { toast } from 'react-toastify';
import showErrors from '@/utils/showErrors';
import { sessionExpired } from '@/utils/notify';
import { useState } from 'react';
import Avatar from '@/components/Avatar/Avatar';
import { declineInvitation } from '@/components/InviteToast/InviteToast';
import { notificationText } from '@/lib/serverWords';
import { partyOf } from '@/lib/party';
import { t } from '@/lib/text';

interface Notif {
  notification_id: number;
  image_url: string;
  message: string;
  title: string;
  link: string;
  count: number;
  is_chat_notif: boolean;
  is_friend_notif: boolean;
  is_tourn_notif: boolean;
  is_match_notif: boolean;
  action_by: string;
}

interface User {
  id: number;
  username: string;
  image_url: string;
}

interface Friend_ {
  user: User;
  is_accepted: boolean;
  is_user_from: boolean;
  blocked: boolean;
}

interface Props {
  notification: Notif;
}

function Notification({ notification }: Props) {
  const router = useRouter();
  const [user, setUser] = useState<Friend_ | undefined>(undefined);
  function goToLink() {
    router.push(notification.link);
  }

  const deleteNotification = async (notification_id: number) => {
    const access = Cookies.get('access');
    try {
      if (access) {
        const csrftoken = Cookies.get('csrftoken') || '';
        const notif = await fetch(
          `${process.env.NEXT_PUBLIC_BACKEND_HOST}/api/notification-delete/${notification_id}`,
          {
            method: 'DELETE',
            headers: {
              Authorization: `Bearer ${access}`,
              'Content-Type': 'application/json',
              'X-CSRFToken': csrftoken,
            },
          },
        );
        const notif_data = await notif.json();
        if (!notif.ok) showErrors(notif_data);
      } else {
        sessionExpired();
      }
    } catch (error) {
      // // console.error(`Error : ${error}`)
    }
  };

  const fetchUserState = async (api: string, message: string, username: string, notification_id: number) => {
    const access = Cookies.get('access');
    if (access) {
      try {
        const csrftoken = Cookies.get('csrftoken') || '';
        const res = await fetch(`${process.env.NEXT_PUBLIC_BACKEND_HOST}/api/${api}`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${access}`,
            'X-CSRFToken': csrftoken,
          },

          body: JSON.stringify({ username: username }),
        });

        const data = await res.json();
        if (!res.ok) {
          // The request is gone, so its notification is out of date
          deleteNotification(notification_id);
          if (res.status === 400) {
            return toast.error(data.error || t('problem.notAllowed'));
          } else throw new Error('Failed to fetch data');
        }

        if (data) {
          if (api === 'friends-remove' || api === 'friends-add') {
            if (api === 'friends-remove' && user) setUser(undefined);
            else {
              setUser({
                user: {
                  id: 0,
                  username: '',
                  image_url: '',
                },
                is_user_from: true,
                is_accepted: false,
                blocked: false,
              });
            }
          } else if (api === 'friends-accept' && user) {
            setUser({
              user: {
                id: user.user.id,
                username: user.user.username,
                image_url: user.user.image_url,
              },
              is_user_from: false,
              is_accepted: true,
              blocked: false,
            });
          }
          toast.success(message);
        }
      } catch (error) {
        // console.error('No response received from server.');
      }
    } else {
      sessionExpired();
    }
  };

  const { title, message } = notificationText(notification);
  const dismiss = () => deleteNotification(notification.notification_id);
  // Whoever invited you sees that you declined
  const party = partyOf(notification.link);
  const decline = () => (party ? declineInvitation(party) : dismiss());
  const open = () => {
    goToLink();
    dismiss();
  };

  return (
    <article className={styles.item}>
      <Avatar src={notification.image_url} width={40} height={40} alt="" onClick={goToLink} />
      <div className={styles.body}>
        <p className={styles.title} onClick={goToLink}>
          {title}
        </p>
        <p className={styles.message}>{message}</p>
        <div className={styles.actions}>
          {notification.is_friend_notif == true && (
            <>
              <button
                type="button"
                className="button small"
                onClick={() =>
                  fetchUserState(
                    'friends-accept',
                    t('friends.done.added'),
                    notification.action_by,
                    notification.notification_id,
                  )
                }
              >
                {t('notification.accept')}
              </button>
              <button
                type="button"
                className="button quiet small"
                onClick={() =>
                  fetchUserState(
                    'friends-remove',
                    t('friends.done.declined'),
                    notification.action_by,
                    notification.notification_id,
                  )
                }
              >
                {t('notification.decline')}
              </button>
            </>
          )}
          {notification.is_match_notif == true && (
            <>
              <button type="button" className="button small" onClick={open}>
                {t('notification.accept')}
              </button>
              <button type="button" className="button quiet small" onClick={decline}>
                {t('notification.decline')}
              </button>
            </>
          )}
          {(notification.is_chat_notif == true || notification.is_tourn_notif) && (
            <button type="button" className="button small" onClick={open}>
              {notification.is_chat_notif == true ? t('notification.openChat') : t('notification.openTournament')}
            </button>
          )}
        </div>
      </div>
      <button type="button" className="icon-button" aria-label={t('notification.dismiss')} onClick={dismiss}>
        <IoClose />
      </button>
    </article>
  );
}

export default Notification;
