'use client';

import { useId } from 'react';
import Dropdown from 'react-bootstrap/Dropdown';
import { IoChevronDown, IoLanguage } from 'react-icons/io5';
import { changeLanguage, languageIds, languages } from '@/lib/languages';
import { currentLanguage, t } from '@/lib/text';
import styles from './LanguageSwitch.module.css';

interface Props {
  className?: string;
  labelClassName?: string;
}

/** Shows the language in use, and opens the list of all of them. */
export default function LanguageSwitch({ className = '', labelClassName }: Props) {
  const language = currentLanguage();

  return (
    <Dropdown align="end">
      <Dropdown.Toggle id={useId()} as="button" type="button" bsPrefix={className} title={t('language.label')}>
        <IoLanguage aria-hidden />
        <span className="visually-hidden">{t('language.label')}: </span>
        <span className={labelClassName}>{languages[language].name}</span>
        <IoChevronDown className={styles.arrow} aria-hidden />
      </Dropdown.Toggle>
      <Dropdown.Menu popperConfig={{ strategy: 'fixed' }}>
        {languageIds.map((id) => (
          <Dropdown.Item
            key={id}
            as="button"
            type="button"
            className={styles.item}
            aria-current={id === language || undefined}
            lang={id}
            onClick={() => id !== language && changeLanguage(id)}
          >
            {languages[id].name}
          </Dropdown.Item>
        ))}
      </Dropdown.Menu>
    </Dropdown>
  );
}

/** All languages next to each other, for a menu that is open already. */
export function LanguageRow() {
  const language = currentLanguage();

  return (
    <div className={`segments ${styles.row}`} role="group" aria-label={t('language.label')}>
      {languageIds.map((id) => (
        <button
          key={id}
          type="button"
          lang={id}
          aria-pressed={id === language}
          onClick={() => id !== language && changeLanguage(id)}
        >
          {languages[id].name}
        </button>
      ))}
    </div>
  );
}
