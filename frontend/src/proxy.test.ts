import { NextRequest } from 'next/server';
import { describe, expect, it } from 'vitest';
import { proxy } from './proxy';

// The rewrite target Next is told to fetch, from the middleware response.
const target = (url: string) => proxy(new NextRequest(url)).headers.get('x-middleware-rewrite');

describe('proxy', () => {
  it("keeps the trailing slash Django's URLs end in", () => {
    expect(target('http://localhost:3000/api/schema/')).toBe('http://localhost:8000/api/schema/');
  });

  it('keeps the path and query as asked', () => {
    expect(target('http://localhost:3000/api/health?x=1')).toBe('http://localhost:8000/api/health?x=1');
  });
});
