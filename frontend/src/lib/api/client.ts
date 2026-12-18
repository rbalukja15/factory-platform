import createClient from 'openapi-fetch';
import type { paths } from './schema';

/**
 * Typed client for the Django API, generated from its OpenAPI schema
 * (`openapi.yaml`, see README). Paths are same-origin: Caddy routes /api/ to
 * Django in production and `next dev` rewrites it in development, so session
 * cookies and CSRF work without CORS.
 */
export const api = createClient<paths>({ baseUrl: '' });
