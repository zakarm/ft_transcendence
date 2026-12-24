'use client';

import ErrorScreen from '@/components/ErrorScreen/ErrorScreen';
import { NO_GRAPHICS } from '@/lib/errors';

/** The menus stay in place around it. */
export default function PageError({ error }: { error: Error }) {
  return <ErrorScreen code={error.message === NO_GRAPHICS ? 'graphics' : '500'} />;
}
