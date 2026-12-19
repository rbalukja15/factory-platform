import { describe, expect, it } from 'vitest';
import { mergeById } from './pages';

describe('mergeById', () => {
  it('appends new rows after the ones shown', () => {
    expect(mergeById([{ id: 'a' }, { id: 'b' }], [{ id: 'c' }])).toEqual([{ id: 'a' }, { id: 'b' }, { id: 'c' }]);
  });

  it('skips rows that are already shown, keeping the first copy', () => {
    expect(mergeById([{ id: 'a', n: 1 }], [{ id: 'a', n: 2 }, { id: 'b', n: 3 }])).toEqual([
      { id: 'a', n: 1 },
      { id: 'b', n: 3 },
    ]);
  });

  it('skips a row repeated inside one page', () => {
    expect(mergeById([], [{ id: 1 }, { id: 1 }])).toEqual([{ id: 1 }]);
  });
});
