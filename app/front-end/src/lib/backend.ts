/** Where the Next.js server reaches Django. Under Docker Compose, that is by its service name. */
export const backend = (process.env.BACKEND_ORIGIN || 'http://back-end:8000').replace(/\/$/, '');
