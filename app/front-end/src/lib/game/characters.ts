import { attackText, characterIds, CharacterId, characters as looks, characterText } from './arsenal';
import { getMatchChoice } from './matchChoice';

export interface Character {
  id: CharacterId;
  name: string;
  image: string;
  /** The same picture without its background. */
  cutout: string;
  /** The background of the portrait, so that a panel in this color continues the picture. */
  color: string;
  attack: { name: string; text: string };
}

const backgrounds: Record<CharacterId, string> = {
  lumen: '#cf3438',
  brakk: '#284852',
  tamsin: '#f2c544',
  nulla: '#1f304e',
  aldric: '#b91b3d',
  vireo: '#472169',
  rusk: '#bf4f28',
  oriel: '#36c3cc',
};

/** The characters as the screens before and after a match show them. */
export const characters: Character[] = characterIds.map((id) => ({
  id,
  // Read while a screen renders, because the words depend on the language of the visitor
  get name() {
    return characterText(id).name;
  },
  image: looks[id].portrait,
  cutout: `/assets/images/characters/${id}.webp`,
  color: backgrounds[id],
  get attack() {
    return attackText(looks[id].attack);
  },
}));

export const characterOf = (id?: string | null) => characters.find((character) => character.id === id);

/** The one this player chose last. */
export const favourite = () => getMatchChoice().character ?? characters[0].id;
