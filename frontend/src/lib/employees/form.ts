import type { components } from '@/lib/api/schema';

export type Employee = components['schemas']['Employee'];
export type EmployeeStatus = components['schemas']['StatusEnum'];
/** What the API takes to create a record; `reason` is optional there. */
export type EmployeeBody = components['schemas']['EmployeeRequest'];
/** A change: some fields, and the reason the audit log keeps. */
export type EmployeePatch = components['schemas']['PatchedEmployeeRequest'] & { reason: string };

export const STATUSES: readonly EmployeeStatus[] = ['active', 'inactive', 'left'];

/** What the form edits: text inputs hold strings, so dates are '' when empty. */
export interface EmployeeForm {
  external_no: string;
  first_name: string;
  last_name: string;
  status: EmployeeStatus;
  hire_date: string;
  leave_date: string;
  department: string;
  is_shift_worker: boolean;
  reason: string;
}

export type FormErrorKey = 'required' | 'leftNeedsDate' | 'onlyLeftHasDate' | 'leaveBeforeHire' | 'reasonRequired';
export type FormErrors = Partial<Record<keyof EmployeeForm, FormErrorKey>>;

export function emptyForm(): EmployeeForm {
  return {
    external_no: '',
    first_name: '',
    last_name: '',
    status: 'active',
    hire_date: '',
    leave_date: '',
    department: '',
    is_shift_worker: true,
    reason: '',
  };
}

export function toForm(employee: Employee): EmployeeForm {
  return {
    external_no: employee.external_no,
    first_name: employee.first_name,
    last_name: employee.last_name ?? '',
    status: employee.status ?? 'active',
    hire_date: employee.hire_date ?? '',
    leave_date: employee.leave_date ?? '',
    department: employee.department ?? '',
    is_shift_worker: employee.is_shift_worker ?? true,
    reason: '',
  };
}

/** The checks the server makes too, so the office sees them before saving. */
export function checkForm(form: EmployeeForm, { editing = false } = {}): FormErrors {
  const errors: FormErrors = {};
  if (!form.external_no.trim()) errors.external_no = 'required';
  if (!form.first_name.trim()) errors.first_name = 'required';
  // ISO dates compare correctly as strings.
  if (form.hire_date && form.leave_date && form.leave_date < form.hire_date) errors.leave_date = 'leaveBeforeHire';
  if (form.status === 'left' && !form.leave_date) errors.leave_date = 'leftNeedsDate';
  if (form.status !== 'left' && form.leave_date) errors.leave_date = 'onlyLeftHasDate';
  if (editing && !form.reason.trim()) errors.reason = 'reasonRequired';
  return errors;
}

/** The record as the API takes it, without the reason. */
export function toBody(form: EmployeeForm): EmployeeBody {
  return {
    external_no: form.external_no.trim(),
    first_name: form.first_name.trim(),
    last_name: form.last_name.trim(),
    status: form.status,
    hire_date: form.hire_date || null,
    leave_date: form.leave_date || null,
    department: form.department.trim(),
    is_shift_worker: form.is_shift_worker,
  };
}

/** Only the fields that differ from `original`, plus the reason; null when nothing changed. */
export function patchFrom(original: Employee, form: EmployeeForm): EmployeePatch | null {
  const before = toBody(toForm(original));
  const after = toBody(form);
  const changed = Object.fromEntries(
    (Object.keys(after) as (keyof EmployeeBody)[]).filter((key) => after[key] !== before[key]).map((key) => [key, after[key]]),
  );
  if (Object.keys(changed).length === 0) return null;
  return { ...changed, reason: form.reason.trim() };
}
