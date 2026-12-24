import type { EffectId } from './arsenal';

/* The same numbers as in game/engine/arsenal.py, so that the player's own paddle or mallet moves like the server's. */
const paces: Partial<Record<EffectId, number>> = { slow: 0.65, stasis: 0.35, crossed: -1 };

export const paceOf = (effects: EffectId[]) => effects.reduce((pace, effect) => pace * (paces[effect] ?? 1), 1);
