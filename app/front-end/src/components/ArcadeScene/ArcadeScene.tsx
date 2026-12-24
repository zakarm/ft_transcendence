'use client';

import { useState } from 'react';
import dynamic from 'next/dynamic';
import Slab from '@/components/Slab/Slab';
import styles from './ArcadeScene.module.css';

/** The words and the buttons are there before it, because it needs a large library. */
const ArcadeTable = dynamic(() => import('./ArcadeTable'), { ssr: false });

interface Props {
  /** Takes the place of the table where 3D can't be drawn. */
  character: string;
  /** Where the edge of the slab is. */
  slabClassName: string;
  /** Where the table is. */
  tableClassName: string;
}

/** The turning arcade table in front of the city, beside the words of a page. */
export default function ArcadeScene({ character, slabClassName, tableClassName }: Props) {
  const [isBroken, setIsBroken] = useState(false);

  return (
    <>
      <Slab character={character} className={`${styles.slab} ${slabClassName}`} isBare={!isBroken} />
      {!isBroken && <ArcadeTable className={`${styles.table} ${tableClassName}`} onError={() => setIsBroken(true)} />}
    </>
  );
}
