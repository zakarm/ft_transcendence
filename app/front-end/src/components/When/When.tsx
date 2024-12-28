'use client';

import { formatMoment } from '@/lib/stats';
import { useTimeZone } from '@/lib/timeZone';

interface Props {
  date: string;
  length?: 'medium' | 'long';
}

/** A day and a time. Browsers and the server don't all put the same signs between the two, which is fine. */
export default function When({ date, length = 'long' }: Props) {
  const timeZone = useTimeZone();
  return (
    <time dateTime={date} suppressHydrationWarning>
      {formatMoment(date, timeZone, length)}
    </time>
  );
}
