import type { FieldError } from '@/lib/settings/forms';
import { KNOWN_MESSAGES } from '@/lib/settings/submit';

/**
 * The text under a field: our own check first, then the server's. The server's
 * text is English, so the few it says most go through `t`; any other shows as sent.
 */
export function fieldMessage(
  t: (key: `errors.${FieldError}`) => string,
  local: FieldError | undefined,
  remote: string | undefined,
): string | undefined {
  if (local) return t(`errors.${local}`);
  if (!remote) return undefined;
  const known = KNOWN_MESSAGES[remote];
  return known ? t(`errors.${known}`) : remote;
}
