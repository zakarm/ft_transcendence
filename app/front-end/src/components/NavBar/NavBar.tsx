'use client';
import { useState } from 'react';
import styles from './NavBar.module.css';

interface Props<Tab extends string> {
  /** The first one is open at the start. */
  tabs: readonly Tab[];
  /** The words on a tab. */
  label: (tab: Tab) => string;
  /** How many things wait behind a tab. */
  counts?: Partial<Record<Tab, number>>;
  /** The open tab, for a page that also changes it in another way. */
  open?: Tab;
  onChange: (tab: Tab) => void;
}

export default function NavBar<Tab extends string>({ tabs, label, counts, open, onChange }: Props<Tab>) {
  const [chosen, setChosen] = useState<Tab>(tabs[0]);
  const current = open ?? chosen;

  return (
    <nav className={styles.tabs}>
      {tabs.map((tab) => (
        <button
          key={tab}
          type="button"
          aria-pressed={tab === current}
          onClick={() => {
            onChange(tab);
            setChosen(tab);
          }}
        >
          {label(tab)}
          {!!counts?.[tab] && <b>{counts[tab]}</b>}
        </button>
      ))}
    </nav>
  );
}
