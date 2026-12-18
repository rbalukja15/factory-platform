import { describe, expect, it } from 'vitest';
import { toHealthStatus } from './health';

const response = (status: number) => new Response(null, { status });
const body = (status: string) => ({ status, sha: 'abc1234', database: status === 'ok' ? 'ok' : 'unavailable' });

describe('toHealthStatus', () => {
  it('is online on a healthy 200', () => {
    expect(toHealthStatus({ data: body('ok'), response: response(200) })).toEqual({ state: 'online', sha: 'abc1234' });
  });

  it('is database down on a 503 with the health body', () => {
    expect(toHealthStatus({ error: body('error'), response: response(503) })).toEqual({
      state: 'databaseDown',
      sha: 'abc1234',
    });
  });

  it('is offline on a 503 from a proxy in front of Django', () => {
    expect(toHealthStatus({ error: '<html>503 Service Unavailable</html>', response: response(503) })).toEqual({
      state: 'offline',
    });
  });

  it('is offline on any other error', () => {
    expect(toHealthStatus({ error: 'Bad Gateway', response: response(502) })).toEqual({ state: 'offline' });
  });
});
