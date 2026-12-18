import type { components } from '@/lib/api/schema';

export type HealthStatus =
  | { state: 'checking' }
  | { state: 'online'; sha: string }
  // The server answered 503 with its health body: it runs, but its database does not.
  | { state: 'databaseDown'; sha: string }
  | { state: 'offline' };

// Generated from the backend's schema, so a change to the body fails the type check.
type HealthBody = components['schemas']['Health'];

function isHealthBody(value: unknown): value is HealthBody {
  return typeof value === 'object' && value !== null && typeof (value as HealthBody).sha === 'string';
}

/** What GET /api/health means for the status card, from openapi-fetch's result. */
export function toHealthStatus(result: { data?: HealthBody; error?: unknown; response: Response }): HealthStatus {
  const { data, error, response } = result;
  if (data?.status === 'ok') return { state: 'online', sha: data.sha };
  // Only Django's own 503 carries the health body. A 503 from Caddy or the host
  // during a restart is plain text: the server is simply not there.
  if (response.status === 503 && isHealthBody(error)) return { state: 'databaseDown', sha: error.sha };
  return { state: 'offline' };
}
