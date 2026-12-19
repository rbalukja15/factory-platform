import type { components } from '@/lib/api/schema';

export type ShiftTemplate = components['schemas']['ShiftTemplate'];
export type DetectionSettings = components['schemas']['DetectionSettings'];
export type Holiday = components['schemas']['Holiday'];

/** The keys of `settings.errors` a field can show. */
export type FieldError =
  | 'required'
  | 'code'
  | 'sameTime'
  | 'minutes'
  | 'moreThanShift'
  | 'tooLarge'
  | 'maxAboveMin'
  | 'reasonRequired'
  | 'dateTaken'
  | 'holidayTaken'
  | 'notInForce';

export type FormErrors<F> = Partial<Record<keyof F, FieldError>>;

/** Minutes in a day, for the length of a shift. */
const DAY = 24 * 60;

function toMinutes(time: string): number {
  const [h, m] = time.split(':').map(Number);
  return h * 60 + m;
}

/** Length of a shift; one that ends at or before its start crosses midnight. */
export function shiftLength(start: string, end: string): number {
  return (((toMinutes(end) - toMinutes(start)) % DAY) + DAY) % DAY || DAY;
}

// ---- Shift templates -------------------------------------------------------

export interface TemplateForm {
  code: string;
  name_sq: string;
  name_en: string;
  start_time: string;
  end_time: string;
  paid_minutes: string;
  is_active: boolean;
  effective_from: string;
  reason: string;
}

export function emptyTemplateForm(): TemplateForm {
  return {
    code: '',
    name_sq: '',
    name_en: '',
    start_time: '',
    end_time: '',
    paid_minutes: '',
    is_active: true,
    effective_from: '',
    reason: '',
  };
}

/** A form that starts from a version (a new version of it, or its correction). */
export function templateToForm(version: ShiftTemplate, effectiveFrom = version.effective_from): TemplateForm {
  return {
    code: version.code,
    name_sq: version.name_sq,
    name_en: version.name_en ?? '',
    start_time: version.start_time.slice(0, 5),
    end_time: version.end_time.slice(0, 5),
    paid_minutes: String(version.paid_minutes),
    is_active: version.is_active ?? true,
    effective_from: effectiveFrom,
    reason: '',
  };
}

export function checkTemplate(form: TemplateForm, { reasonRequired = false } = {}): FormErrors<TemplateForm> {
  const errors: FormErrors<TemplateForm> = {};
  if (!/^[A-Za-z0-9]{1,8}$/.test(form.code.trim())) errors.code = 'code';
  if (!form.name_sq.trim()) errors.name_sq = 'required';
  if (!form.start_time) errors.start_time = 'required';
  if (!form.end_time) errors.end_time = 'required';
  if (form.start_time && form.end_time && form.start_time === form.end_time) errors.end_time = 'sameTime';
  const paid = Number(form.paid_minutes);
  if (form.paid_minutes.trim() === '' || !Number.isInteger(paid) || paid < 0) errors.paid_minutes = 'minutes';
  else if (form.start_time && form.end_time && !errors.end_time && paid > shiftLength(form.start_time, form.end_time))
    errors.paid_minutes = 'moreThanShift';
  if (!form.effective_from) errors.effective_from = 'required';
  if (reasonRequired && !form.reason.trim()) errors.reason = 'reasonRequired';
  return errors;
}

export function templateBody(form: TemplateForm) {
  return {
    code: form.code.trim().toUpperCase(),
    name_sq: form.name_sq.trim(),
    name_en: form.name_en.trim(),
    start_time: form.start_time,
    end_time: form.end_time,
    paid_minutes: Number(form.paid_minutes),
    is_active: form.is_active,
    effective_from: form.effective_from,
  };
}

// ---- Detection settings ----------------------------------------------------

export const DETECTION_NUMBERS = [
  'dedupe_window_minutes',
  'start_tolerance_before_minutes',
  'start_tolerance_after_minutes',
  'end_tolerance_before_minutes',
  'end_tolerance_after_minutes',
  'min_shift_minutes',
  'max_shift_minutes',
] as const;
export const DETECTION_SWITCHES = ['allow_doubles', 'use_104_as_fallback'] as const;

export type DetectionNumber = (typeof DETECTION_NUMBERS)[number];
export type DetectionSwitch = (typeof DETECTION_SWITCHES)[number];

/** What the server enforces too: tolerances up to six hours, duplicate window up to an hour. */
export const DETECTION_MAX: Partial<Record<DetectionNumber, number>> = {
  dedupe_window_minutes: 60,
  start_tolerance_before_minutes: 360,
  start_tolerance_after_minutes: 360,
  end_tolerance_before_minutes: 360,
  end_tolerance_after_minutes: 360,
};

export type DetectionForm = Record<DetectionNumber, string> &
  Record<DetectionSwitch, boolean> & { effective_from: string; reason: string };

/** The values a company starts with: what a new version begins from when there is none. */
export const DETECTION_DEFAULTS: Record<DetectionNumber, number> = {
  dedupe_window_minutes: 3,
  start_tolerance_before_minutes: 30,
  start_tolerance_after_minutes: 30,
  end_tolerance_before_minutes: 30,
  end_tolerance_after_minutes: 30,
  min_shift_minutes: 120,
  max_shift_minutes: 1020,
};

export function detectionToForm(
  version: Partial<DetectionSettings> | undefined,
  effectiveFrom: string,
): DetectionForm {
  const numbers = Object.fromEntries(
    DETECTION_NUMBERS.map((name) => [name, String(version?.[name] ?? DETECTION_DEFAULTS[name])]),
  ) as Record<DetectionNumber, string>;
  return {
    ...numbers,
    allow_doubles: version?.allow_doubles ?? true,
    use_104_as_fallback: version?.use_104_as_fallback ?? true,
    effective_from: effectiveFrom,
    reason: '',
  };
}

export function checkDetection(form: DetectionForm, { reasonRequired = false } = {}): FormErrors<DetectionForm> {
  const errors: FormErrors<DetectionForm> = {};
  for (const name of DETECTION_NUMBERS) {
    const value = Number(form[name]);
    if (form[name].trim() === '' || !Number.isInteger(value) || value < 0) errors[name] = 'minutes';
    else if (value > (DETECTION_MAX[name] ?? 32767)) errors[name] = 'tooLarge';
  }
  if (!errors.min_shift_minutes && !errors.max_shift_minutes && Number(form.min_shift_minutes) >= Number(form.max_shift_minutes))
    errors.max_shift_minutes = 'maxAboveMin';
  if (!form.effective_from) errors.effective_from = 'required';
  if (reasonRequired && !form.reason.trim()) errors.reason = 'reasonRequired';
  return errors;
}

export function detectionBody(form: DetectionForm) {
  return {
    ...(Object.fromEntries(DETECTION_NUMBERS.map((name) => [name, Number(form[name])])) as Record<DetectionNumber, number>),
    allow_doubles: form.allow_doubles,
    use_104_as_fallback: form.use_104_as_fallback,
    effective_from: form.effective_from,
  };
}

// ---- Holidays --------------------------------------------------------------

export interface HolidayForm {
  date: string;
  name: string;
  is_paid: boolean;
  reason: string;
}

export const emptyHolidayForm = (): HolidayForm => ({ date: '', name: '', is_paid: true, reason: '' });

export const holidayToForm = (holiday: Holiday): HolidayForm => ({
  date: holiday.date,
  name: holiday.name,
  is_paid: holiday.is_paid ?? true,
  reason: '',
});

export function checkHoliday(form: HolidayForm, { reasonRequired = false } = {}): FormErrors<HolidayForm> {
  const errors: FormErrors<HolidayForm> = {};
  if (!form.date) errors.date = 'required';
  if (!form.name.trim()) errors.name = 'required';
  if (reasonRequired && !form.reason.trim()) errors.reason = 'reasonRequired';
  return errors;
}

export function holidayBody(form: HolidayForm) {
  return { date: form.date, name: form.name.trim(), is_paid: form.is_paid };
}

/** Only the fields that differ, for a PATCH; null when nothing changed. */
export function changedFields<T extends object>(before: T, after: T): Partial<T> | null {
  const changed = (Object.keys(after) as (keyof T)[]).filter((key) => after[key] !== before[key]);
  return changed.length ? Object.fromEntries(changed.map((key) => [key, after[key]])) as Partial<T> : null;
}
