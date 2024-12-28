import { currentLanguage, currentLocale } from '@/lib/text';

/* The back end and the list of countries write names of months and countries in English. These write them in the
   language of the player. */

const months = Array.from({ length: 12 }, (_, month) =>
  new Date(Date.UTC(2024, month, 1)).toLocaleDateString('en-US', { month: 'long', timeZone: 'UTC' }),
);

export function monthName(name: string) {
  const month = months.indexOf(name);
  if (month < 0) return name;
  return new Date(Date.UTC(2024, month, 1)).toLocaleDateString(currentLocale(), { month: 'long', timeZone: 'UTC' });
}

let regions: Map<string, string> | undefined;

/** The codes of the countries, by their English names. */
function findRegions() {
  const names = new Intl.DisplayNames('en', { type: 'region', fallback: 'none' });
  const letters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('');
  const codes = letters.flatMap((first) => letters.map((second) => first + second));
  return new Map(codes.map((code) => [names.of(code) ?? '', code]));
}

export function countryName(name: string) {
  if (!name || currentLanguage() === 'en') return name;
  const code = (regions ??= findRegions()).get(name);
  return (code && new Intl.DisplayNames(currentLocale(), { type: 'region' }).of(code)) || name;
}

/** Where a player lives, which is saved as "Morocco/Khouribga", the way it is written: "Khouribga, Morocco". */
export function placeName(location: string) {
  const [country, ...rest] = location.split('/');
  return [...rest, countryName(country)].join(', ');
}
