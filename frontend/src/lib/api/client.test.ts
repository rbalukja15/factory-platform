import { afterEach, describe, expect, it, vi } from 'vitest';
import { csrfMiddleware } from './client';

type OnRequest = NonNullable<typeof csrfMiddleware.onRequest>;
const run = (request: Request) =>
  (csrfMiddleware.onRequest as OnRequest)({ request } as Parameters<OnRequest>[0]) as Promise<Request | undefined>;

function withCookie(cookie: string) {
  vi.stubGlobal('document', { cookie });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('csrfMiddleware', () => {
  it("sends Django's CSRF cookie back as a header on writes", async () => {
    withCookie('sessionid=s; csrftoken=tok123');
    const request = await run(new Request('http://localhost/api/v1/auth/logout/', { method: 'POST' }));
    expect(request?.headers.get('X-CSRFToken')).toBe('tok123');
  });

  it('leaves reads alone', async () => {
    withCookie('csrftoken=tok123');
    expect(await run(new Request('http://localhost/api/v1/auth/me/'))).toBeUndefined();
  });

  it('fetches the cookie first when the browser has none', async () => {
    const doc = { cookie: '' };
    vi.stubGlobal('document', doc);
    const fetchMock = vi.fn(async () => {
      doc.cookie = 'csrftoken=fresh';
      return new Response(null, { status: 204 });
    });
    vi.stubGlobal('fetch', fetchMock);
    const request = await run(new Request('http://localhost/api/v1/auth/login/', { method: 'POST' }));
    expect(fetchMock).toHaveBeenCalledWith('/api/v1/auth/csrf/', { credentials: 'same-origin' });
    expect(request?.headers.get('X-CSRFToken')).toBe('fresh');
  });
});
