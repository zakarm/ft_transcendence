'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import Dropdown from 'react-bootstrap/Dropdown';
import { IoLogOut, IoPerson, IoSettingsSharp } from 'react-icons/io5';
import Avatar from '@/components/Avatar/Avatar';
import { LanguageRow } from '@/components/LanguageSwitch/LanguageSwitch';
import { signOut } from '@/components/sign-out/signOut';
import SoundToggle from '@/components/SoundToggle/SoundToggle';
import { t } from '@/lib/text';
import styles from './AccountMenu.module.css';

interface Props {
  /** The same on the server and in the browser. The frame shows this menu twice, each with its own. */
  id: string;
  name: string;
  image: string | null;
}

/** The player's picture, and what belongs to the player and not to a page. */
export default function AccountMenu({ id, name, image }: Props) {
  const router = useRouter();
  const item = `dropdown-item ${styles.item}`;

  return (
    <Dropdown className={styles.account} autoClose="outside">
      <Dropdown.Toggle id={id} as="button" type="button" bsPrefix={styles.toggle} title={t('nav.account')}>
        <span className={styles.picture}>
          <Avatar src={image} width={40} height={40} alt="" />
        </span>
        <span className="visually-hidden">{t('nav.account')}: </span>
        <span className={`truncate ${styles.name}`}>{name}</span>
      </Dropdown.Toggle>
      <Dropdown.Menu popperConfig={{ strategy: 'fixed' }}>
        <Dropdown.Item as={Link} href="/profile" className={styles.item}>
          <IoPerson aria-hidden /> {t('nav.profile')}
        </Dropdown.Item>
        <Dropdown.Item as={Link} href="/settings" className={styles.item}>
          <IoSettingsSharp aria-hidden /> {t('nav.settings')}
        </Dropdown.Item>
        <SoundToggle className={item} labelClassName={styles.label} />
        <LanguageRow />
        <Dropdown.Item as="button" type="button" className={styles.item} onClick={() => signOut(router)}>
          <IoLogOut aria-hidden /> {t('nav.signOut')}
        </Dropdown.Item>
      </Dropdown.Menu>
    </Dropdown>
  );
}
