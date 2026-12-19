import { describe, expect, it } from 'vitest';
import { fieldErrors, settle } from './submit';

const answer = (status: number, data?: unknown, error?: unknown) =>
  Promise.resolve({ data, error, response: new Response(null, { status: status === 204 ? 204 : status }) });

describe('fieldErrors', () => {
  it('takes the first message of each field', () => {
    expect(fieldErrors({ reason: ['Say why.', 'More'], date: 'Taken' })).toEqual({ reason: 'Say why.', date: 'Taken' });
  });
  it('ignores a body that is not an object', () => {
    expect(fieldErrors(undefined)).toEqual({});
    expect(fieldErrors('oops')).toEqual({});
  });
});

describe('settle', () => {
  it('passes the data of a success, and none for a 204', async () => {
    expect(await settle(answer(201, { id: 'x' }))).toEqual({ kind: 'ok', data: { id: 'x' } });
    expect((await settle(answer(204))).kind).toBe('ok');
  });
  it('turns a 400 into field errors', async () => {
    expect(await settle(answer(400, undefined, { date: ['Taken'] }))).toEqual({
      kind: 'problem',
      problem: 'save',
      fields: { date: 'Taken' },
    });
  });
  it('asks to sign in again on 401', async () => {
    expect(await settle(answer(401))).toEqual({ kind: 'login' });
  });
  it('tells forbidden, server and offline apart', async () => {
    expect(await settle(answer(403))).toMatchObject({ problem: 'forbidden' });
    expect(await settle(answer(500))).toMatchObject({ problem: 'server' });
    expect(await settle(Promise.reject(new TypeError('network')))).toMatchObject({ problem: 'offline' });
  });
});
