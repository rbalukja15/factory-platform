/** The audit fields shown, in the order the form has them. Others (company) are left out. */
export const HISTORY_FIELDS = [
  'external_no',
  'first_name',
  'last_name',
  'status',
  'hire_date',
  'leave_date',
  'department',
  'is_shift_worker',
  'needs_review',
] as const;
export type HistoryField = (typeof HISTORY_FIELDS)[number];

export interface Change {
  field: HistoryField;
  before: unknown;
  after: unknown;
}

type Snapshot = Record<string, unknown> | null | undefined;

const isBlank = (value: unknown) => value === null || value === undefined || value === '' || value === false;

/**
 * One audit entry as a list of changes. An update stores only what changed;
 * a create stores the whole record, so blank starting values are skipped.
 */
export function changesOf(entry: { before: unknown; after: unknown }): Change[] {
  const before = entry.before as Snapshot;
  const after = (entry.after as Snapshot) ?? {};
  return HISTORY_FIELDS.filter((field) => field in after || (before && field in before))
    .map((field) => ({ field, before: before ? before[field] : null, after: after[field] }))
    .filter((change) => (before ? true : !isBlank(change.after)));
}
