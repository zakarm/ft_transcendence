import type { Metadata } from 'next';
import { gameName } from './brand';
import { getText } from './serverText';
import type { TextKey } from './text';

/** Every page has a name of its own, which is the first thing a screen reader says there. */
export const pageTitle = (name: string): Metadata => ({ title: `${name} · ${gameName}` });

/** The "generateMetadata" of a page with this name. */
export const titled = (key: TextKey) => async () => pageTitle((await getText())(key));
