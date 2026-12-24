/** Pages that the server sends with their data in them. All others start in the browser, once the player is known. */
const serverPages = [/^\/(rankings|profile)$/, /^\/(profile|match)\/[^/]+$/, /^\/game\/Tournament\/[^/]+\/results$/];

export const isServerPage = (pathname: string) => serverPages.some((page) => page.test(pathname));
