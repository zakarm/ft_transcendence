import { NextRequest, NextResponse } from 'next/server';
import { isErrorCode } from '@/lib/errors';

// Some proxies turn the "(app)" folder in a script's address into "%28app%29". Next.js then can't find the
// scripts of pages like /profile/[username], and those pages stay blank.
const scripts = '/_next/static/chunks/app/%28app%29/';

/** Sends visitors without a session to the sign-in page before any of the page is sent. */
export function middleware(request: NextRequest) {
  const { cookies, nextUrl } = request;
  if (nextUrl.pathname.startsWith(scripts)) {
    const script = nextUrl.clone();
    script.pathname = nextUrl.pathname.replace('%28', '(').replace('%29', ')');
    return NextResponse.rewrite(script);
  }
  // Pages are sent as 200, so that a page made for an error gets its status here
  if (nextUrl.pathname.startsWith('/error/')) {
    const code = nextUrl.pathname.slice('/error/'.length);
    return isErrorCode(code) ? NextResponse.rewrite(nextUrl, { status: Number(code) }) : NextResponse.next();
  }
  if (cookies.has('access') || cookies.has('refresh')) return NextResponse.next();
  const signIn = nextUrl.clone();
  signIn.pathname = '/sign-in';
  signIn.search = '';
  return NextResponse.redirect(signIn);
}

export const config = {
  matcher: [
    '/_next/static/chunks/app/%28app%29/:path*',
    '/error/:path*',
    '/friends/:path*',
    '/game/:path*',
    '/match/:path*',
    '/profile/:path*',
    '/rankings/:path*',
    '/settings/:path*',
    '/tournaments/:path*',
  ],
};
