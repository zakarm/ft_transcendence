import type en from '@/text/en.json';
import { languages, type Language } from '@/lib/languages';

/** Words that change with a number, one for each plural form of the language. */
type Plural = Partial<Record<Intl.LDMLPluralRule, string>> & { other: string };

type Keys<T> = {
  [K in keyof T & string]: T[K] extends string | { other: string } ? K : `${K}.${Keys<T[K]>}`;
}[keyof T & string];

export type TextKey = Keys<typeof en>;

export type Texts = typeof en;

export type Values = Record<string, string | number>;

export type Translate = (key: TextKey, values?: Values) => string;

/**
 * Makes the function that writes the words of one language. "{name}" in a text is replaced by the value with that
 * name. A text with plural forms picks the one for "count".
 */
export function translator(language: Language, texts: Texts): Translate {
  const { locale, direction } = languages[language];
  const plurals = new Intl.PluralRules(locale);
  const numbers = new Intl.NumberFormat(locale, { maximumFractionDigits: 1 });

  // A name in Latin letters inside an Arabic sentence would otherwise mix up the order of the signs around it
  const write = (value: string | number) =>
    typeof value === 'string' && direction === 'rtl' ? `\u2068${value}\u2069` : String(value);

  return (key, values = {}) => {
    let text = key.split('.').reduce<any>((group, part) => group[part], texts) as string | Plural;
    if (typeof text !== 'string') {
      const count = Number(values.count);
      text = text[plurals.select(count)] ?? text.other;
      values = { ...values, count: numbers.format(count) };
    }
    return text.replace(/\{(\w+)\}/g, (whole, name) => (name in values ? write(values[name]) : whole));
  };
}
