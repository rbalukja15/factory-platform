import { describe, expect, it } from 'vitest';
import { toLocale } from './config';

describe('toLocale', () => {
  it('keeps a supported language', () => {
    expect(toLocale('en')).toBe('en');
  });

  it('falls back to Albanian for a missing or unknown cookie', () => {
    expect(toLocale(undefined)).toBe('sq');
    expect(toLocale('de')).toBe('sq');
  });
});
