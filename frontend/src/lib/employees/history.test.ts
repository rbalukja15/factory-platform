import { describe, expect, it } from 'vitest';
import { changesOf } from './history';

describe('changesOf', () => {
  it('lists the fields that changed, in form order', () => {
    expect(
      changesOf({ before: { status: 'active', department: 'Prodhim' }, after: { department: 'Zyra', status: 'left' } }),
    ).toEqual([
      { field: 'status', before: 'active', after: 'left' },
      { field: 'department', before: 'Prodhim', after: 'Zyra' },
    ]);
  });

  it('shows what a new record started with, but not its bookkeeping', () => {
    expect(
      changesOf({
        before: null,
        after: { company: 'c1', external_no: '7', first_name: 'Ana', last_name: '', needs_review: false },
      }),
    ).toEqual([
      { field: 'external_no', before: null, after: '7' },
      { field: 'first_name', before: null, after: 'Ana' },
    ]);
  });
});
