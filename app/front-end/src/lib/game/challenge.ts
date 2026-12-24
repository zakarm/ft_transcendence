import Cookies from 'js-cookie';
import { toast } from 'react-toastify';
import { matchChoiceQuery } from './matchChoice';
import { fromServer } from '@/lib/serverWords';
import { t } from '@/lib/text';

/* Invites a friend to a private match, then opens its page to wait for them. */
export default function challenge(friendId: number, open: (url: string) => void, game: 'pong' | 'hockey' = 'pong') {
  const access = Cookies.get('access');
  if (!access) return;
  const { user_id } = JSON.parse(atob(access.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')));
  const socket = new WebSocket(
    `${process.env.NEXT_PUBLIC_BACKEND_WS_HOST}/ws/pingpong/private/?token=${access}&private=${user_id}_${friendId}&game=${game}&${matchChoiceQuery()}`,
  );
  socket.onmessage = (event) => {
    const { message } = JSON.parse(event.data);
    if (message.action === 'generated')
      open(`/game/${game === 'hockey' ? 'hockey' : 'RemoteMatchGame/'}?room=${message.room_name}`);
    else if (message.action === 'error') toast.error(fromServer(message.error));
    socket.close();
  };
  socket.onerror = () => toast.error(t('friends.challengeFailed'));
}
