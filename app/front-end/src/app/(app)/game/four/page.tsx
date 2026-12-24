'use client';
import { Suspense } from 'react';
import { useSearchParams } from 'next/navigation';
import Play from '@/components/Four/Play';

/* "?room=" is the match of a party, and "?with=computer" plays against three computers. */
function PlayFromAddress() {
  const params = useSearchParams();
  // A rematch changes the room in the address, but it is still the same visit
  return <Play room={params.get('room')} isPractice={params.get('with') === 'computer'} />;
}

export default function FourPage() {
  return (
    <Suspense>
      <PlayFromAddress />
    </Suspense>
  );
}
