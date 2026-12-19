import { describe, expect, it } from 'vitest';
import {
  changedFields,
  checkDetection,
  checkHoliday,
  checkTemplate,
  detectionBody,
  detectionToForm,
  shiftLength,
  templateBody,
  templateToForm,
  type ShiftTemplate,
} from './forms';

const MORNING: ShiftTemplate = {
  id: 't1',
  code: 'M',
  name_sq: 'Mëngjes',
  name_en: 'Morning',
  start_time: '06:00:00',
  end_time: '14:00:00',
  crosses_midnight: false,
  duration_minutes: 480,
  paid_minutes: 480,
  is_active: true,
  effective_from: '2026-01-01',
  effective_to: null,
  created_at: '2026-12-19T10:00:00Z',
};

describe('shiftLength', () => {
  it('measures a day shift, a night shift over midnight and a full day', () => {
    expect(shiftLength('06:00', '14:00')).toBe(480);
    expect(shiftLength('22:00', '06:00')).toBe(480);
    expect(shiftLength('07:00', '15:30')).toBe(510);
    expect(shiftLength('06:00', '06:00')).toBe(1440);
  });
});

describe('checkTemplate', () => {
  const filled = { ...templateToForm(MORNING, '2027-01-01') };

  it('accepts a version copied from the one in force', () => {
    expect(checkTemplate(filled)).toEqual({});
  });
  it('wants the basics', () => {
    expect(checkTemplate({ ...filled, code: '', name_sq: ' ', start_time: '', effective_from: '' })).toEqual({
      code: 'code',
      name_sq: 'required',
      start_time: 'required',
      effective_from: 'required',
    });
  });
  it('refuses a shift without length and more pay than shift', () => {
    expect(checkTemplate({ ...filled, end_time: '06:00' })).toEqual({ end_time: 'sameTime' });
    expect(checkTemplate({ ...filled, paid_minutes: '500' })).toEqual({ paid_minutes: 'moreThanShift' });
  });
  it('lets a night shift be paid up to its length across midnight', () => {
    expect(checkTemplate({ ...filled, start_time: '22:00', end_time: '06:00', paid_minutes: '480' })).toEqual({});
  });
  it('wants a reason only when correcting', () => {
    expect(checkTemplate(filled, { reasonRequired: true })).toEqual({ reason: 'reasonRequired' });
  });
  it('rejects minutes that are not whole numbers', () => {
    expect(checkTemplate({ ...filled, paid_minutes: '7.5' })).toEqual({ paid_minutes: 'minutes' });
    expect(checkTemplate({ ...filled, paid_minutes: '' })).toEqual({ paid_minutes: 'minutes' });
  });
});

describe('templateBody', () => {
  it('writes the code in capitals and times without seconds', () => {
    expect(templateBody({ ...templateToForm(MORNING), code: ' m ' })).toMatchObject({
      code: 'M',
      start_time: '06:00',
      paid_minutes: 480,
    });
  });
});

describe('detection', () => {
  const start = detectionToForm(undefined, '2027-01-01');

  it('starts from the defaults when there is no version yet', () => {
    expect(start.dedupe_window_minutes).toBe('3');
    expect(checkDetection(start)).toEqual({});
  });
  it('copies the version in force', () => {
    const form = detectionToForm({ start_tolerance_before_minutes: 45, allow_doubles: false }, '2027-02-01');
    expect(form.start_tolerance_before_minutes).toBe('45');
    expect(form.allow_doubles).toBe(false);
    expect(detectionBody(form).start_tolerance_before_minutes).toBe(45);
  });
  it('checks the same limits as the server', () => {
    expect(checkDetection({ ...start, end_tolerance_after_minutes: '361' })).toEqual({ end_tolerance_after_minutes: 'tooLarge' });
    expect(checkDetection({ ...start, dedupe_window_minutes: '61' })).toEqual({ dedupe_window_minutes: 'tooLarge' });
    expect(checkDetection({ ...start, min_shift_minutes: '600', max_shift_minutes: '600' })).toEqual({ max_shift_minutes: 'maxAboveMin' });
    expect(checkDetection({ ...start, min_shift_minutes: '-1' })).toEqual({ min_shift_minutes: 'minutes' });
  });
});

describe('holiday', () => {
  it('needs a date and a name, and a reason to change', () => {
    expect(checkHoliday({ date: '', name: ' ', is_paid: true, reason: '' }, { reasonRequired: true })).toEqual({
      date: 'required',
      name: 'required',
      reason: 'reasonRequired',
    });
  });
});

describe('changedFields', () => {
  it('keeps only what differs, or null', () => {
    expect(changedFields({ a: 1, b: 'x' }, { a: 1, b: 'y' })).toEqual({ b: 'y' });
    expect(changedFields({ a: 1 }, { a: 1 })).toBeNull();
  });
});
