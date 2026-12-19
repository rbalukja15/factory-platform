/** Append a page to what is shown, skipping rows already shown: pages can overlap when rows are added meanwhile. */
export function mergeById<T extends { id: string | number }>(current: readonly T[], incoming: readonly T[]): T[] {
  const seen = new Set(current.map((row) => row.id));
  const merged = [...current];
  for (const row of incoming) {
    if (seen.has(row.id)) continue;
    seen.add(row.id);
    merged.push(row);
  }
  return merged;
}
