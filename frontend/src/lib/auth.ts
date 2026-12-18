/** Pages anyone may open, signed in or not. Everything else needs a session. */
export const PUBLIC_PATHS = ['/login', '/forgot-password', '/reset-password'] as const;

/** Django's session cookie (SESSION_COOKIE_NAME). Only its presence is checked here. */
export const SESSION_COOKIE = 'sessionid';
/** Django's CSRF cookie (CSRF_COOKIE_NAME), sent back as the X-CSRFToken header. */
export const CSRF_COOKIE = 'csrftoken';

export function isPublicPath(pathname: string): boolean {
  return PUBLIC_PATHS.some((p) => pathname === p || pathname.startsWith(`${p}/`));
}

/**
 * Where to go after signing in. Only a path on this site: `?next=//evil.example`
 * or `?next=https://…` would otherwise send a fresh session somewhere else.
 */
export function safeNext(value: string | null | undefined): string {
  if (!value || !value.startsWith('/')) return '/';
  // Resolve it as the browser will (which drops tabs and newlines, so
  // `/\t/evil.example` becomes `//evil.example`) and keep it only if it stays here.
  const base = 'http://same.invalid';
  let url: URL;
  try {
    url = new URL(value, base);
  } catch {
    return '/';
  }
  if (url.origin !== base || isPublicPath(url.pathname)) return '/';
  return url.pathname + url.search + url.hash;
}

/** The login URL that brings the user back to `pathname` afterwards. */
export function loginUrl(pathAndQuery: string): string {
  const next = safeNext(pathAndQuery);
  return next === '/' ? '/login' : `/login?next=${encodeURIComponent(next)}`;
}

/** One cookie's value from a `document.cookie` string. */
export function readCookie(cookies: string, name: string): string | undefined {
  for (const part of cookies.split(';')) {
    const [key, ...rest] = part.trim().split('=');
    if (key === name) return decodeURIComponent(rest.join('='));
  }
  return undefined;
}
