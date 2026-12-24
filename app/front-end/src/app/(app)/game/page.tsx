import { Suspense } from 'react';
import Lobby from '@/components/Lobby/Lobby';
import Loader from '@/components/Loader/Loader';

export default function LobbyPage() {
  return (
    <Suspense fallback={<Loader size="page" />}>
      <Lobby />
    </Suspense>
  );
}
