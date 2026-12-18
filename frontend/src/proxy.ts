import { NextResponse, type NextRequest } from 'next/server';
import { isPublicPath, loginUrl, SESSION_COOKIE } from '@/lib/auth';

// Where /api/ goes when the browser talks to Next directly (`next dev`, or
// `next start` without Caddy). Behind Caddy (infra/), /api/ goes to Django
// before it reaches Next, so that branch never runs there.
const apiOrigin = process.env.API_ORIGIN ?? 'http://localhost:8000';

/**
 * Two jobs:
 *
 * - Forwards /api/ to Django with the path exactly as asked. A rewrite in
 *   next.config drops the trailing slash Django's URLs end in, and Django then
 *   redirects back to the slashed URL in a loop.
 * - Sends a browser without a session cookie to /login before any app page
 *   renders. Only the cookie's presence is checked: an expired session still
 *   gets through, and the page's GET /api/v1/auth/me (src/lib/session.tsx)
 *   sends it to /login. Django alone decides what a session may see.
 */
export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  if (pathname.startsWith('/api/')) {
    // Django sees its own host after the rewrite. It needs the browser's, as
    // behind Caddy, for the CSRF origin check and the links it emails.
    const headers = new Headers(request.headers);
    headers.set('x-forwarded-host', request.nextUrl.host);
    return NextResponse.rewrite(new URL(pathname + search, apiOrigin), { request: { headers } });
  }
  if (!isPublicPath(pathname) && !request.cookies.has(SESSION_COOKIE)) {
    return NextResponse.redirect(new URL(loginUrl(pathname + search), request.url));
  }
  return NextResponse.next();
}

export const config = {
  // Everything except Next's own files and the public assets the browser (and
  // the install prompt) fetch without a session.
  matcher: [
    '/api/:path*',
    '/((?!_next/|icons/|logo/|manifest.webmanifest|icon.svg|favicon.ico|robots.txt).*)',
  ],
};
