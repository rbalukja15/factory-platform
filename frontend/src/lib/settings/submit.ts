/** Sending a settings form: what came back, in the three ways the screen reacts. */

import type { FieldError } from '@/lib/settings/forms';

export type Problem = 'save' | 'offline' | 'forbidden' | 'server' | 'nothingChanged';

export type Outcome<T> =
  | { kind: 'ok'; data: T }
  /** The session ended: sign in again and come back. */
  | { kind: 'login' }
  | { kind: 'problem'; problem: Problem; fields: Record<string, string> };

/** The first message of each field in a DRF 400 body. */
export function fieldErrors(body: unknown): Record<string, string> {
  if (!body || typeof body !== 'object') return {};
  return Object.fromEntries(
    Object.entries(body as Record<string, unknown>).map(([key, value]) => [
      key,
      Array.isArray(value) ? String(value[0]) : String(value),
    ]),
  );
}

/** The server's own texts are English; these have Albanian too, matched on the exact text. */
export const KNOWN_MESSAGES: Record<string, FieldError> = {
  'There is already a version from this date.': 'dateTaken',
  'There is already a holiday on this day.': 'holidayTaken',
  'Say why this record is changed.': 'reasonRequired',
  'This version is already in force or has ended. Add a new version from a later date instead.': 'notInForce',
};

export async function settle<T>(
  request: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<Outcome<T>> {
  try {
    const { data, error, response } = await request;
    if (response.ok) return { kind: 'ok', data: data as T };
    if (response.status === 400) return { kind: 'problem', problem: 'save', fields: fieldErrors(error) };
    if (response.status === 401) return { kind: 'login' };
    return { kind: 'problem', problem: response.status === 403 ? 'forbidden' : 'server', fields: {} };
  } catch {
    return { kind: 'problem', problem: 'offline', fields: {} };
  }
}
