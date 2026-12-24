import Cookies from 'js-cookie';
import { TableColors, defaultColors } from './tableView';

const colorKeys = Object.keys(defaultColors) as (keyof TableColors)[];

const request = (options?: RequestInit) =>
  fetch(`${process.env.NEXT_PUBLIC_BACKEND_HOST}/api/game-settings`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${Cookies.get('access')}`,
      'X-CSRFToken': Cookies.get('csrftoken') || '',
    },
  });

const rememberColors = (colors: Partial<TableColors>) =>
  colorKeys.forEach((key) => colors[key] && Cookies.set(key, colors[key] as string));

/* The colors this browser used last, ready before the server answers */
export const lastColors = () =>
  Object.fromEntries(colorKeys.map((key) => [key, Cookies.get(key) || defaultColors[key]])) as unknown as TableColors;

/* The colors saved in the player's account */
export async function loadColors(): Promise<TableColors> {
  const response = await request();
  if (!response.ok) throw new Error('Cannot load the table colors');
  const data = await response.json();
  const colors = Object.fromEntries(
    colorKeys.map((key) => [key, data[key] || defaultColors[key]]),
  ) as unknown as TableColors;
  rememberColors(colors);
  return colors;
}

/* Saves the same settings as the Game tab of the settings page */
export async function saveTable(changes: Partial<TableColors> & { current_table_view?: string }) {
  // Without an account, this browser remembers the colors
  if (!Cookies.get('access')) return rememberColors(changes);
  const response = await request({ method: 'PUT', body: JSON.stringify(changes) });
  if (!response.ok) throw new Error('Cannot save the table');
  rememberColors(changes);
}
