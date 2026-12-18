import createClient, { type Middleware } from 'openapi-fetch';
import { CSRF_COOKIE, readCookie } from '@/lib/auth';
import type { paths } from './schema';

const SAFE_METHODS = new Set(['GET', 'HEAD', 'OPTIONS', 'TRACE']);

/** Django's CSRF token from its cookie, fetching the cookie first if the browser has none yet. */
async function csrfToken(): Promise<string | undefined> {
  const existing = readCookie(document.cookie, CSRF_COOKIE);
  if (existing) return existing;
  await fetch('/api/v1/auth/csrf/', { credentials: 'same-origin' });
  return readCookie(document.cookie, CSRF_COOKIE);
}

/**
 * Django checks CSRF on every POST, PATCH and DELETE from a browser session,
 * login included: send its cookie back as the X-CSRFToken header.
 */
export const csrfMiddleware: Middleware = {
  async onRequest({ request }) {
    if (SAFE_METHODS.has(request.method) || typeof document === 'undefined') return undefined;
    const token = await csrfToken();
    if (token) request.headers.set('X-CSRFToken', token);
    return request;
  },
};

/**
 * Typed client for the Django API, generated from its OpenAPI schema
 * (`openapi.yaml`, see README). Paths are same-origin: Caddy routes /api/ to
 * Django in production and src/proxy.ts forwards it in development, so the
 * session cookie and CSRF work without CORS.
 */
export const api = createClient<paths>({ baseUrl: '', credentials: 'same-origin' });
api.use(csrfMiddleware);
