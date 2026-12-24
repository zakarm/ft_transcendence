import { contrastIsHigh } from '@/lib/preferences';
import { t } from '@/lib/text';

/* Everything a player can choose or pick up in a match: styles, arenas, characters with their attacks, and orbs. The
   server knows them by the same ids, in game/engine/arsenal.py, and that file decides what they do. Their names and
   descriptions are in src/text/en.json. */

export type Style = 'arcade' | 'classic';
export type ArenaId = 'court' | 'skyline' | 'emberforge' | 'frosthollow' | 'tidegate';
export type CharacterId = 'lumen' | 'brakk' | 'tamsin' | 'nulla' | 'aldric' | 'vireo' | 'rusk' | 'oriel';
export type AttackId =
  | 'blind_spot'
  | 'hammerfall'
  | 'sunspin'
  | 'stasis'
  | 'last_stand'
  | 'crosswire'
  | 'feint'
  | 'long_reach';
export type OrbId = 'grow' | 'shrink' | 'slow' | 'rush' | 'shield';
/** What an attack or an orb does to a player for a while. */
export type EffectId = 'grow' | 'reach' | 'shrink' | 'slow' | 'stasis' | 'crossed' | 'shield' | 'barrier';

export const FULL_ENERGY = 4;
/** How fast paddles pick up speed on the ice of Frosthollow. Elsewhere they do so at once. */
export const ICE_GRIP = 0.008;

export const styles: Style[] = ['arcade', 'classic'];

export interface ArenaLook {
  background: string;
  /** Null for the court, which has the player's own color. */
  table: string | null;
  /** The table's lines, and whatever shines around it. */
  glow: string;
  /** A second color, for contrast. */
  accent: string;
  /** Of the light that falls on the table. */
  light: string;
}

export const arenas: Record<ArenaId, ArenaLook> = {
  court: { background: '#0d0d17', table: null, glow: '#ff4655', accent: '#ece8e1', light: '#ffffff' },
  skyline: { background: '#0b0720', table: '#1c1140', glow: '#ff3fb4', accent: '#29e0ff', light: '#cfc4ff' },
  emberforge: { background: '#150705', table: '#2b130d', glow: '#ff7a1c', accent: '#ffd15c', light: '#ffc9a3' },
  frosthollow: { background: '#0d1f31', table: '#1b4260', glow: '#a8ecff', accent: '#ffffff', light: '#e2f6ff' },
  tidegate: { background: '#02191b', table: '#07383a', glow: '#2fe0bd', accent: '#f0c35a', light: '#c9fff2' },
};

const highContrastLook: ArenaLook = {
  background: '#000000',
  table: '#000000',
  glow: '#ffffff',
  accent: '#ff8cf5',
  light: '#ffffff',
};

/** The colors of an arena, or the same strong ones everywhere when the player asked for high contrast. */
export const lookOf = (arena: ArenaId) => (contrastIsHigh() ? highContrastLook : arenas[arena]);

export const arenaIds = Object.keys(arenas) as ArenaId[];

export const characters: Record<CharacterId, { attack: AttackId; portrait: string; color: string }> = {
  lumen: { attack: 'blind_spot', portrait: '/assets/images/players/player-1.jpg', color: '#3fe6ee' },
  brakk: { attack: 'hammerfall', portrait: '/assets/images/players/player-2.jpg', color: '#e2b04a' },
  tamsin: { attack: 'sunspin', portrait: '/assets/images/players/player-3.jpg', color: '#ff8a2b' },
  nulla: { attack: 'stasis', portrait: '/assets/images/players/player-4.jpg', color: '#6d9bff' },
  aldric: { attack: 'last_stand', portrait: '/assets/images/players/player-5.jpg', color: '#ff4a62' },
  vireo: { attack: 'crosswire', portrait: '/assets/images/players/player-6.jpg', color: '#46f07a' },
  rusk: { attack: 'feint', portrait: '/assets/images/players/player-7.jpg', color: '#ff6a2e' },
  oriel: { attack: 'long_reach', portrait: '/assets/images/players/player-8.jpg', color: '#47c8f0' },
};

export const characterIds = Object.keys(characters) as CharacterId[];

/** Icons are filled paths in a box of 24 by 24, with the even-odd rule. */
export const attackIcons: Record<AttackId, string> = {
  blind_spot: 'M1 12c3-5 7-7.5 11-7.5S20 7 23 12c-3 5-7 7.5-11 7.5S4 17 1 12zM12 8a4 4 0 100 8 4 4 0 000-8z',
  hammerfall: 'M3 2h14l4 4-4 4h-3v12h-4V10H3z',
  sunspin: 'M12 2a10 10 0 1010 10h-4a6 6 0 11-6-6v4l7-6-7-6z',
  stasis: 'M12 1l9.5 5.5v11L12 23l-9.5-5.5v-11zM12 6L7 9v6l5 3 5-3V9z',
  last_stand: 'M2 4h9v5H2zM13 4h9v5h-9zM2 11h5v4H2zM9 11h6v4H9zM17 11h5v4h-5zM2 17h9v4H2zM13 17h9v4h-9z',
  crosswire: 'M2 5h5l9 10v-3l6 5-6 5v-3h-2L5 9H2zM2 19h3l4-4.5 1.8 2L7 23H2zM13 9l3-4V2l6 5-6 5V9l-1.2 2z',
  feint: 'M2 3h7l4 9h3V8l6 6-6 6v-4h-6L6 7H2z',
  long_reach: 'M10 1h4v22h-4zM6 6v12l-5-6zM18 6v12l5-6z',
};

export const orbs: Record<OrbId, { color: string; icon: string }> = {
  grow: { color: '#3ddc97', icon: 'M12 1l5 6h-3v10h3l-5 6-5-6h3V7H7z' },
  shrink: { color: '#b57bff', icon: 'M10.5 1h3v5H17l-5 5-5-5h3.5zM10.5 23h3v-5H17l-5-5-5 5h3.5z' },
  slow: { color: '#5cc8ff', icon: 'M5 2h14v4l-5 6 5 6v4H5v-4l5-6-5-6z' },
  rush: { color: '#ff7a3d', icon: 'M14 1L4 14h7l-2 9 11-14h-7z' },
  shield: { color: '#ffd35c', icon: 'M12 1l9 3v8c0 5.5-4 9-9 11-5-2-9-5.5-9-11V4z' },
};

/** The color of anything an attack or an orb leaves on the table. */
export const effectColors: Record<EffectId | AttackId | OrbId, string> = {
  ...(Object.fromEntries(Object.values(characters).map(({ attack, color }) => [attack, color])) as Record<
    AttackId,
    string
  >),
  ...(Object.fromEntries(Object.entries(orbs).map(([id, { color }]) => [id, color])) as Record<OrbId, string>),
  reach: characters.oriel.color,
  crossed: characters.vireo.color,
  barrier: characters.aldric.color,
};

const attackOfEffect: Partial<Record<string, AttackId>> = {
  reach: 'long_reach',
  crossed: 'crosswire',
  barrier: 'last_stand',
};

/** The name of an effect is that of the attack or the orb it comes from. */
export const effectName = (id: EffectId | AttackId | OrbId) =>
  id in orbs ? orbText(id as OrbId).name : attackText(attackOfEffect[id] ?? (id as AttackId)).name;

export const orbIds = Object.keys(orbs) as OrbId[];

export const styleText = (style: Style) => ({
  name: t(`arsenal.style.${style}.name`),
  text: t(`arsenal.style.${style}.text`),
});

/** "rule" is what the arena does to a match of Pong, in the arcade style. */
export const arenaText = (arena: ArenaId) => ({
  name: t(`arsenal.arena.${arena}.name`),
  rule: t(`arsenal.arena.${arena}.rule`),
});

/** What the arena does to a match of a game that uses the arsenal. */
export const arenaRule = (arena: ArenaId, game: 'pong' | 'hockey') =>
  game === 'hockey' ? t(`hockey.arena.${arena}`) : arenaText(arena).rule;

/** "role" says in a few words how the character plays. */
export const characterText = (character: CharacterId) => ({
  name: t(`arsenal.character.${character}.name`),
  role: t(`arsenal.character.${character}.role`),
});

export const attackText = (attack: AttackId) => ({
  name: t(`arsenal.attack.${attack}.name`),
  text: t(`arsenal.attack.${attack}.text`),
});

/** "text" is what the orb does in Pong. */
export const orbText = (orb: OrbId) => ({
  name: t(`arsenal.orb.${orb}.name`),
  text: t(`arsenal.orb.${orb}.text`),
});
