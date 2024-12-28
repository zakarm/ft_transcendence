'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import Computer from '@/app/(app)/game/(computer)/Computer';
import { accessTimeLeft } from '@/lib/session';

export default function GuestMatch() {
  const router = useRouter();
  const [isSignedIn] = useState(() => accessTimeLeft() > 0);

  // Players with an account keep their matches, and don't take the place of a guest
  useEffect(() => {
    if (isSignedIn) router.replace('/game/Computer');
  }, []);

  return isSignedIn ? null : <Computer isGuest />;
}
