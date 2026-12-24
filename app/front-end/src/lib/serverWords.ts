import { achievementOf, achievementText } from '@/lib/achievements';
import { t, type TextKey } from '@/lib/text';

/* Most answers of the back end come in the language of the visitor already, see "locale" there. The ones here don't:
   messages of WebSockets, and notifications, which are saved once and may be read in another language. */

const messages: Record<string, TextKey> = {
  'You are not friends with this user.': 'serverMessage.notFriends',
  'This conversation is blocked.': 'serverMessage.blocked',
  'Message is too long.': 'serverMessage.tooLong',
  'Invalid message.': 'serverMessage.invalid',
  "This match has ended or isn't yours": 'serverMessage.matchOver',
  'You can only invite friends and people you played today': 'serverMessage.inviteKnown',
  'You can only invite friends': 'serverMessage.inviteFriends',
  "This player can't be invited again": 'serverMessage.notAgain',
  "This room is closed or you aren't invited": 'serverMessage.roomClosed',
  'This room is full': 'serverMessage.roomFull',
  'Too many matches are running. Try again in a minute.': 'lobby.problem.busy',
};

/** A message of a WebSocket, in the language of the player. */
export const fromServer = (message: string) => (message in messages ? t(messages[message]) : message);

/** The server has no words for the computer in other languages. */
export const writtenName = <T extends string | null | undefined>(name: T) =>
  name === 'Computer' ? t('common.computer') : name;

interface Notification {
  title: string;
  message: string;
}

type Kind = 'party' | 'trails' | 'game' | 'tournament' | 'friendAccepted' | 'friendRequest';

const kinds: Record<string, Kind> = {
  'Party invite': 'party',
  'Light trails invite': 'trails',
  'Game Invite': 'game',
  'Game warning!': 'tournament',
  'Friend request accepted': 'friendAccepted',
  'Friend request': 'friendRequest',
};

/** The words of a notification, in the language of the player. */
export function notificationText({ title, message }: Notification): Notification {
  if (title === 'Achievement unlocked') {
    const name = achievementOf(message);
    return { title: t('notification.achievement.title'), message: name ? achievementText(name).title : message };
  }
  if (title === 'New message') {
    const [, name, text] = /^A new message from (\S+): ([^]*)$/.exec(message) ?? [];
    return {
      title: t('notification.chat.title'),
      message: name ? t('notification.chat.message', { name, text }) : message,
    };
  }
  if (!(title in kinds)) return { title, message };
  const kind = kinds[title];
  // All of these start with the name of a player. Names have no spaces.
  return {
    title: t(`notification.${kind}.title`),
    message: t(`notification.${kind}.message`, { name: message.split(' ')[0] }),
  };
}
