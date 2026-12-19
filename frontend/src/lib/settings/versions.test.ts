import { describe, expect, it } from 'vitest';
import { dayAfter, durationText, groupVersions, hhmm, todayIn, versionState } from './versions';

describe('todayIn', () => {
  it('uses the zone, not UTC', () => {
    // 23:30 UTC on 31 December is already 1 January in Tirana (UTC+1).
    const now = new Date('2026-12-31T23:30:00Z');
    expect(todayIn('Europe/Tirane', now)).toBe('2027-01-01');
    expect(todayIn('UTC', now)).toBe('2026-12-31');
  });
});

describe('versionState', () => {
  const today = '2027-03-10';
  it('is planned before it starts', () => {
    expect(versionState({ effective_from: '2027-03-11', effective_to: null }, today)).toBe('planned');
  });
  it('is current on its first and its last day', () => {
    expect(versionState({ effective_from: '2027-03-10', effective_to: null }, today)).toBe('current');
    expect(versionState({ effective_from: '2027-01-01', effective_to: '2027-03-10' }, today)).toBe('current');
  });
  it('is past once its last day has gone', () => {
    expect(versionState({ effective_from: '2027-01-01', effective_to: '2027-03-09' }, today)).toBe('past');
  });
});

describe('dayAfter', () => {
  it('crosses month and year ends', () => {
    expect(dayAfter('2027-02-28')).toBe('2027-03-01');
    expect(dayAfter('2026-12-31')).toBe('2027-01-01');
  });
});

describe('groupVersions', () => {
  it('groups by key and puts the newest version first', () => {
    const rows = [
      { code: 'M', effective_from: '2026-01-01' },
      { code: 'A', effective_from: '2026-01-01' },
      { code: 'M', effective_from: '2027-01-01' },
    ];
    expect(groupVersions(rows, (r) => r.code)).toEqual([
      { key: 'M', versions: [rows[2], rows[0]] },
      { key: 'A', versions: [rows[1]] },
    ]);
  });
});

describe('text', () => {
  it('cuts seconds off a time', () => expect(hhmm('06:00:00')).toBe('06:00'));
  it('writes durations', () => {
    expect(durationText(480)).toBe('8 h');
    expect(durationText(510)).toBe('8 h 30 min');
    expect(durationText(45)).toBe('45 min');
  });
});
