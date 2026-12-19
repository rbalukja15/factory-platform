import { formatDate } from '@/lib/employees/dates';

/** "from 01.01.2026 until 31.12.2026" for a version, in the viewer's language. */
export function periodText(
  version: { effective_from: string; effective_to: string | null },
  locale: string,
  words: { from: string; until: string },
): string {
  const from = `${words.from} ${formatDate(version.effective_from, locale)}`;
  return version.effective_to ? `${from} ${words.until} ${formatDate(version.effective_to, locale)}` : from;
}
