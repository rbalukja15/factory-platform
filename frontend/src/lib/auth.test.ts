import { describe, expect, it } from 'vitest';
import { isPublicPath, loginUrl, readCookie, safeNext } from './auth';

describe('safeNext', () => {
  it('keeps a path on this site', () => {
    expect(safeNext('/employees/1?month=2026-12')).toBe('/employees/1?month=2026-12');
  });

  it('refuses anything that leaves the site', () => {
    for (const value of [
      '//evil.example',
      '/\\evil.example',
      '/\t/evil.example',
      '/\n/evil.example',
      'https://evil.example',
      'evil',
      '',
      null,
      undefined,
    ]) {
      expect(safeNext(value)).toBe('/');
    }
  });

  it('does not send a signed-in user back to the login pages', () => {
    expect(safeNext('/login')).toBe('/');
    expect(safeNext('/reset-password?uid=x')).toBe('/');
  });
});

describe('loginUrl', () => {
  it('carries the page to come back to', () => {
    expect(loginUrl('/exceptions?date=2026-12-18')).toBe('/login?next=%2Fexceptions%3Fdate%3D2026-12-18');
  });

  it('stays plain for the home page', () => {
    expect(loginUrl('/')).toBe('/login');
  });
});

describe('isPublicPath', () => {
  it('opens only the sign-in pages', () => {
    expect(isPublicPath('/login')).toBe(true);
    expect(isPublicPath('/forgot-password')).toBe(true);
    expect(isPublicPath('/')).toBe(false);
    expect(isPublicPath('/loginx')).toBe(false);
  });
});

describe('readCookie', () => {
  it('finds one cookie among several', () => {
    expect(readCookie('a=1; csrftoken=abc%3D; b=2', 'csrftoken')).toBe('abc=');
    expect(readCookie('a=1', 'csrftoken')).toBeUndefined();
  });
});
