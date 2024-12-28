/** @type {import('next').NextConfig} */

// Where the Django server runs, for example https://my-api.onrender.com. This is the only setting a
// hosted front end needs. API calls then go through /backend on this app's own domain, so the login
// cookies set by the back end reach the browser. WebSockets connect to the back end directly.
const backendOrigin = process.env.BACKEND_ORIGIN?.replace(/\/$/, '');

// Addresses from before the five pages. Notifications and bookmarks still hold them.
const movedPages = [
  { source: '/dashboard', destination: '/game' },
  { source: '/game/trails/:path*', destination: '/game' },
  { source: '/game/Tournament', destination: '/tournaments' },
  { source: '/leaderboard', destination: '/rankings' },
  {
    source: '/statistics',
    has: [{ type: 'query', key: 'player', value: '(?<player>.+)' }],
    destination: '/profile/:player?tab=statistics',
  },
  { source: '/statistics', destination: '/profile?tab=statistics' },
  { source: '/chat', destination: '/friends' },
  { source: '/achievements', destination: '/profile?tab=badges' },
];

const nextConfig = {
  ...(backendOrigin && {
    env: {
      NEXT_PUBLIC_BACKEND_HOST: '/backend',
      NEXT_PUBLIC_BACKEND_WS_HOST: backendOrigin.replace(/^http/, 'ws'),
    },
  }),
  async rewrites() {
    return backendOrigin ? [{ source: '/backend/:path*', destination: `${backendOrigin}/:path*` }] : [];
  },
  async redirects() {
    return movedPages.map((page) => ({ ...page, permanent: false }));
  },
  // Pictures, fonts and models have no version in their name, so browsers keep them for a day and then
  // go on showing them while they look for a newer one.
  async headers() {
    return [
      {
        source: '/:folder(assets|fonts|3D)/:path*',
        headers: [{ key: 'Cache-Control', value: 'public, max-age=86400, stale-while-revalidate=2592000' }],
      },
    ];
  },
  // A back end on a free plan can need a minute to wake up. The default gives up after 30 seconds.
  experimental: {
    proxyTimeout: 120_000,
    // Going back to a page seen in the last half minute shows it at once, instead of its loading screen
    staleTimes: { dynamic: 30 },
  },
  // Every page is sent with its title in the head, not only to search engines. Screen readers say it first.
  htmlLimitedBots: /.*/,
  compress: true,
  // Pages use plain <img>. This turns off /_next/image, so that nobody can make the server resize pictures.
  images: { unoptimized: true },
  reactStrictMode: false,
};

export default nextConfig;
