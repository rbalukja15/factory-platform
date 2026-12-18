import { NextRequest } from 'next/server';
import { describe, expect, it } from 'vitest';
import { proxy } from './proxy';

// The rewrite target Next is told to fetch, from the middleware response.
const target = (url: string) => proxy(new NextRequest(url)).headers.get('x-middleware-rewrite');

const visit = (url: string, cookie?: string) =>
  proxy(new NextRequest(url, cookie ? { headers: { cookie } } : undefined));

describe('proxy: /api/', () => {
  it("keeps the trailing slash Django's URLs end in", () => {
    expect(target('http://localhost:3000/api/schema/')).toBe('http://localhost:8000/api/schema/');
  });

  it('keeps the path and query as asked', () => {
    expect(target('http://localhost:3000/api/health?x=1')).toBe('http://localhost:8000/api/health?x=1');
  });

  it("tells Django the browser's host, for CSRF and emailed links", () => {
    const response = proxy(new NextRequest('http://localhost:3000/api/v1/auth/login/'));
    expect(response.headers.get('x-middleware-request-x-forwarded-host')).toBe('localhost:3000');
  });

  it('forwards the API without a session too: Django answers for itself', () => {
    expect(target('http://localhost:3000/api/v1/auth/me/')).toBe('http://localhost:8000/api/v1/auth/me/');
  });
});

describe('proxy: pages', () => {
  it('sends a browser without a session to the login page, and back afterwards', () => {
    const response = visit('http://localhost:3000/exceptions?date=2026-12-18');
    expect(response.status).toBe(307);
    expect(response.headers.get('location')).toBe(
      'http://localhost:3000/login?next=%2Fexceptions%3Fdate%3D2026-12-18',
    );
  });

  it('lets a browser with a session cookie through', () => {
    const response = visit('http://localhost:3000/', 'sessionid=abc');
    expect(response.headers.get('location')).toBeNull();
    expect(response.headers.get('x-middleware-next')).toBe('1');
  });

  it('leaves the sign-in pages open', () => {
    for (const path of ['/login', '/forgot-password', '/reset-password?uid=x&token=y']) {
      expect(visit(`http://localhost:3000${path}`).headers.get('location')).toBeNull();
    }
  });
});
