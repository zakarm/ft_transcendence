'use client';

import { useEffect } from 'react';

/** On a free plan the back end sleeps when nobody visits. This wakes it while the visitor is still reading or typing. */
export default function WakeServer() {
  useEffect(() => {
    fetch(`${process.env.NEXT_PUBLIC_BACKEND_HOST}/api/health`).catch(() => {});
  }, []);

  return null;
}
