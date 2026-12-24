import Link from 'next/link';
import { usePathname, useSearchParams } from 'next/navigation';
import tabStyles from '@/components/NavBar/NavBar.module.css';
import { tabOf, tabs, type CareerTab } from '@/lib/career';
import { t } from '@/lib/text';
import styles from './CareerTabs.module.css';

/** The tab is in the address, so that a link can lead to it. */
export const useCareerTab = (): CareerTab => tabOf(useSearchParams().get('tab'));

const useTabLink = () => {
  const pathname = usePathname();
  return (tab: CareerTab) => (tab === 'overview' ? pathname : `${pathname}?tab=${tab}`);
};

export function TabLink({ tab, children }: { tab: CareerTab; children: React.ReactNode }) {
  return (
    <Link href={useTabLink()(tab)} className="panel-link" prefetch>
      {children}
    </Link>
  );
}

export default function CareerTabs({ tab }: { tab: CareerTab }) {
  const linkTo = useTabLink();
  return (
    <nav className={`${tabStyles.tabs} ${styles.tabs}`} aria-label={t('career.tab.label')}>
      {tabs.map((id) => (
        <Link key={id} href={linkTo(id)} aria-current={id === tab ? 'page' : undefined} scroll={false} replace prefetch>
          {t(`career.tab.${id}`)}
        </Link>
      ))}
    </nav>
  );
}
