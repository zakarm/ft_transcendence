'use client';
import { Suspense } from 'react';
import { useSearchParams } from 'next/navigation';
import Computer from '../(computer)/Computer';
import RemoteMatchGame from '../(remote-match-game)/RemoteMatchGame';

/* "?room=" is a match with a friend, and "?with=computer" is practice. */
function PlayFromAddress() {
  const isPractice = useSearchParams().get('with') === 'computer';
  return isPractice ? <Computer game="hockey" /> : <RemoteMatchGame game="hockey" />;
}

export default function HockeyPage() {
  return (
    <Suspense>
      <PlayFromAddress />
    </Suspense>
  );
}
