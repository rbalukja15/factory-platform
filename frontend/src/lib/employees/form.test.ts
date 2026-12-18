import { describe, expect, it } from 'vitest';
import { checkForm, emptyForm, patchFrom, toBody, toForm, type Employee } from './form';

const ARBEN: Employee = {
  id: 'e1',
  external_no: '101',
  first_name: 'Arben',
  last_name: 'Hoxha',
  full_name: 'Arben Hoxha',
  status: 'active',
  hire_date: '2024-03-01',
  leave_date: null,
  department: 'Prodhim',
  is_shift_worker: true,
  needs_review: false,
  created_at: '2026-12-18T10:00:00Z',
  updated_at: '2026-12-18T10:00:00Z',
};

describe('checkForm', () => {
  it('needs a number and a first name', () => {
    expect(checkForm(emptyForm())).toEqual({ external_no: 'required', first_name: 'required' });
    expect(checkForm({ ...emptyForm(), external_no: '  ', first_name: 'A' })).toEqual({ external_no: 'required' });
  });

  it('checks the leave date like the server', () => {
    const base = { ...emptyForm(), external_no: '1', first_name: 'A' };
    expect(checkForm({ ...base, status: 'left' })).toEqual({ leave_date: 'leftNeedsDate' });
    expect(checkForm({ ...base, status: 'left', hire_date: '2026-05-01', leave_date: '2026-04-01' })).toEqual({
      leave_date: 'leaveBeforeHire',
    });
    expect(checkForm({ ...base, status: 'left', hire_date: '2026-05-01', leave_date: '2026-05-01' })).toEqual({});
  });

  it('allows a leave date only for someone who left', () => {
    const base = { ...emptyForm(), external_no: '1', first_name: 'A', leave_date: '2026-01-01' };
    expect(checkForm({ ...base, status: 'active' })).toEqual({ leave_date: 'onlyLeftHasDate' });
    expect(checkForm({ ...base, status: 'inactive' })).toEqual({ leave_date: 'onlyLeftHasDate' });
  });

  it('needs a reason only when editing', () => {
    const form = toForm(ARBEN);
    expect(checkForm(form, { editing: true })).toEqual({ reason: 'reasonRequired' });
    expect(checkForm({ ...form, reason: 'Typo' }, { editing: true })).toEqual({});
  });
});

describe('toBody', () => {
  it('trims text and sends empty dates as null', () => {
    expect(toBody({ ...emptyForm(), external_no: ' 7 ', first_name: ' Ana ', department: ' Zyra ' })).toEqual({
      external_no: '7',
      first_name: 'Ana',
      last_name: '',
      status: 'active',
      hire_date: null,
      leave_date: null,
      department: 'Zyra',
      is_shift_worker: true,
    });
  });
});

describe('patchFrom', () => {
  it('sends only what changed, with the reason', () => {
    const form = { ...toForm(ARBEN), department: 'Zyra', reason: ' Moved ' };
    expect(patchFrom(ARBEN, form)).toEqual({ department: 'Zyra', reason: 'Moved' });
  });

  it('is null when nothing changed', () => {
    expect(patchFrom(ARBEN, { ...toForm(ARBEN), first_name: ' Arben ', reason: 'x' })).toBeNull();
  });
});
