'use client';

import { createContext, useContext } from 'react';

export const SignedInContext = createContext(false);

/** False until the player is known to have a session, so nothing asks the back end too early. */
export const useSignedIn = () => useContext(SignedInContext);
