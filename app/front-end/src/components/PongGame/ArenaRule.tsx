import { useEffect, useState } from 'react';
import { announce } from '@/lib/announce';
import { ArenaId, arenaText, arenas } from '@/lib/game/arsenal';
import styles from './ArenaRule.module.css';

const SECONDS = 7;

/* Tells the players where they are and what is special there, while the match begins. */
export default function ArenaRule({ arena, rule = arenaText(arena).rule }: { arena: ArenaId; rule?: string }) {
  const [isShown, setIsShown] = useState(true);
  useEffect(() => {
    announce(`${arenaText(arena).name}. ${rule}`);
    const timer = setTimeout(() => setIsShown(false), SECONDS * 1000);
    return () => clearTimeout(timer);
  }, []);

  if (!isShown) return null;
  const { name } = arenaText(arena);
  return (
    <p className={styles.rule} style={{ '--glow': arenas[arena].glow } as React.CSSProperties}>
      <strong>{name}</strong>
      {rule}
    </p>
  );
}
