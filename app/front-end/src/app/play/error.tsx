'use client';

import ErrorScreen from '@/components/ErrorScreen/ErrorScreen';
import { NO_GRAPHICS } from '@/lib/errors';
import { t } from '@/lib/text';

export default function PlayError({ error }: { error: Error }) {
  return (
    <ErrorScreen
      code={error.message === NO_GRAPHICS ? 'graphics' : '500'}
      link={{ href: '/', label: t('error.home') }}
      fullscreen
    />
  );
}
