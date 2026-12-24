'use client';
import dynamic from 'next/dynamic';
import Loader from '@/components/Loader/Loader';

/** What the match shows depends on what this browser remembers, so the server can't draw it. */
export default dynamic(() => import('./GuestMatch'), { ssr: false, loading: () => <Loader size="page" /> });
