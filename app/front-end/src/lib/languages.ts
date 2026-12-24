import Cookies from 'js-cookie';

/* The languages of the game. The words of each are in src/text, in a file with the same name. */

export const languages = {
  en: { name: 'English', locale: 'en-US', direction: 'ltr' },
  fr: { name: 'Français', locale: 'fr-FR', direction: 'ltr' },
  // The Moroccan form, which writes numbers with the digits 0 to 9
  ar: { name: 'العربية', locale: 'ar-MA', direction: 'rtl' },
} as const;

export type Language = keyof typeof languages;

export const languageIds = Object.keys(languages) as Language[];

/** The cookie that holds the choice of the visitor. The back end reads it too, for its messages. */
export const languageCookie = 'language';

const isLanguage = (value: string | undefined): value is Language => languageIds.includes(value as Language);

/** What the visitor chose, or else the language their browser asks for first among ours. */
export function pickLanguage(chosen: string | undefined, accepted: string | null): Language {
  if (isLanguage(chosen)) return chosen;
  const wanted = (accepted ?? '')
    .split(',')
    .map((part) => {
      const [tag, quality] = part.trim().split(/;\s*q=/);
      return { language: tag.split('-')[0].toLowerCase(), quality: quality ? Number(quality) : 1 };
    })
    .filter(({ language, quality }) => isLanguage(language) && quality > 0)
    .sort((one, other) => other.quality - one.quality);
  return (wanted[0]?.language as Language) ?? 'en';
}

export function changeLanguage(language: string) {
  Cookies.set(languageCookie, language, { path: '/', expires: 365, sameSite: 'lax' });
  // The server writes the page again, in the other language
  window.location.reload();
}
