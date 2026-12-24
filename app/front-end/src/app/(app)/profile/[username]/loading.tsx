'use client';

import Loader from '@/components/Loader/Loader';
import { t } from '@/lib/text';

/** Shows as soon as the link is pressed, while the server prepares the page. */
export default function Loading() {
  return <Loader size="page" label={t('profile.loadingOther')} />;
}
