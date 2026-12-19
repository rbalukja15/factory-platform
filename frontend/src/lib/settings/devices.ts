export type LastSeen = { kind: 'never' } | { kind: 'minutes' | 'hours' | 'days'; n: number };

/** How long ago something last arrived, in the coarsest unit that says it. */
export function lastSeen(iso: string | null, now: Date = new Date()): LastSeen {
  if (!iso) return { kind: 'never' };
  const minutes = Math.max(0, Math.floor((now.getTime() - new Date(iso).getTime()) / 60_000));
  if (minutes < 60) return { kind: 'minutes', n: minutes };
  if (minutes < 24 * 60) return { kind: 'hours', n: Math.floor(minutes / 60) };
  return { kind: 'days', n: Math.floor(minutes / (24 * 60)) };
}
