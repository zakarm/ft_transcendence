'use client';

import { ServerAnswers, type SentAnswers } from '@/lib/serverAnswers';

export default function ServerAnswersProvider({
  sent,
  children,
}: {
  sent: SentAnswers | null;
  children: React.ReactNode;
}) {
  return <ServerAnswers.Provider value={sent}>{children}</ServerAnswers.Provider>;
}
