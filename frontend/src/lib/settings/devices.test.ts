import { describe, expect, it } from 'vitest';
import { lastSeen } from './devices';

const now = new Date('2027-01-05T12:00:00Z');

describe('lastSeen', () => {
  it('is never when nothing has arrived', () => {
    expect(lastSeen(null, now)).toEqual({ kind: 'never' });
  });
  it('counts minutes under an hour, hours under a day, then days', () => {
    expect(lastSeen('2027-01-05T11:59:40Z', now)).toEqual({ kind: 'minutes', n: 0 });
    expect(lastSeen('2027-01-05T11:15:00Z', now)).toEqual({ kind: 'minutes', n: 45 });
    expect(lastSeen('2027-01-05T09:00:00Z', now)).toEqual({ kind: 'hours', n: 3 });
    expect(lastSeen('2027-01-03T11:00:00Z', now)).toEqual({ kind: 'days', n: 2 });
  });
  it('treats a clock slightly ahead of ours as just now', () => {
    expect(lastSeen('2027-01-05T12:00:30Z', now)).toEqual({ kind: 'minutes', n: 0 });
  });
});
