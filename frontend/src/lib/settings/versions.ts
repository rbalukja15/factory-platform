/** Versioned settings (shift templates, detection): helpers shared by their screens. */

export type VersionState = 'past' | 'current' | 'planned';

/** Today as an ISO date in the company's time zone: day boundaries are never the browser's. */
export function todayIn(timeZone: string, now: Date = new Date()): string {
  // en-CA writes 2026-12-19.
  return new Intl.DateTimeFormat('en-CA', { timeZone, year: 'numeric', month: '2-digit', day: '2-digit' }).format(now);
}

/** Whether a version has ended, is in force, or starts later. ISO dates compare as strings. */
export function versionState(
  version: { effective_from: string; effective_to: string | null },
  today: string,
): VersionState {
  if (version.effective_from > today) return 'planned';
  if (version.effective_to && version.effective_to < today) return 'past';
  return 'current';
}

/** The day after an ISO date: the earliest day a new version may start from. */
export function dayAfter(isoDate: string): string {
  const next = new Date(`${isoDate}T00:00:00Z`);
  next.setUTCDate(next.getUTCDate() + 1);
  return next.toISOString().slice(0, 10);
}

/** Versions grouped by `key`, groups in order of first appearance, each newest first. */
export function groupVersions<T extends { effective_from: string }>(
  versions: readonly T[],
  key: (version: T) => string,
): { key: string; versions: T[] }[] {
  const groups = new Map<string, T[]>();
  for (const version of versions) groups.set(key(version), [...(groups.get(key(version)) ?? []), version]);
  return [...groups].map(([name, list]) => ({
    key: name,
    versions: [...list].sort((a, b) => b.effective_from.localeCompare(a.effective_from)),
  }));
}

/** "06:00:00" as "06:00". */
export function hhmm(time: string): string {
  return time.slice(0, 5);
}

/** Minutes as "8 h" or "8 h 30 min". */
export function durationText(minutes: number): string {
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  if (hours === 0) return `${rest} min`;
  return rest === 0 ? `${hours} h` : `${hours} h ${rest} min`;
}
