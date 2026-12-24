'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { preload } from '@/lib/pageData';
import { t } from '@/lib/text';
import { pages } from './pages';
import styles from './Menu.module.css';

/** The way to the five pages: a column beside the page, or a bar under it on phones. */
export default function Menu({ isBar = false }: { isBar?: boolean }) {
  const pathname = usePathname();

  return (
    <nav className={isBar ? styles.bar : styles.column} aria-label={t('nav.main')}>
      <ul>
        {pages.map(({ href, label, Icon, covers, data }) => {
          const isHere = covers.test(pathname);
          return (
            <li key={href}>
              <Link
                href={href}
                aria-current={isHere ? 'page' : undefined}
                title={t(label)}
                // The whole page, not only its loading screen, so that it opens at once
                prefetch
                onPointerEnter={() => data && !isHere && preload(data)}
              >
                <Icon aria-hidden />
                <span>{t(label)}</span>
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
