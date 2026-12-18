import { NextResponse, type NextRequest } from 'next/server';

// Where /api/ goes when the browser talks to Next directly (`next dev`, or
// `next start` without Caddy). In production Caddy routes /api/ to Django
// before it reaches Next (M0-3), so this never runs there.
const apiOrigin = process.env.API_ORIGIN ?? 'http://localhost:8000';

/**
 * Forwards /api/ to Django with the path exactly as asked. A rewrite in
 * next.config drops the trailing slash Django's URLs end in, and Django then
 * redirects back to the slashed URL in a loop.
 */
export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  return NextResponse.rewrite(new URL(pathname + search, apiOrigin));
}

export const config = { matcher: '/api/:path*' };
