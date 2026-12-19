'use client';

import { useEffect, useState, type FormEvent } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useTranslations } from 'next-intl';
import {
  Alert,
  Autocomplete,
  Button,
  FormControlLabel,
  FormHelperText,
  MenuItem,
  Stack,
  Switch,
  TextField,
} from '@mui/material';
import { PageHeader, Panel } from '@rbalukja15/ui-components';
import { api } from '@/lib/api/client';
import { loginUrl } from '@/lib/auth';
import {
  checkForm,
  emptyForm,
  patchFrom,
  STATUSES,
  toBody,
  toForm,
  type Employee,
  type EmployeeForm as Form,
  type FormErrors,
} from '@/lib/employees/form';

const NUMBER_TAKEN_EN = 'Another employee already has this terminal number.';
const REASON_REQUIRED_EN = 'Say why this record is changed.';

/** The model's column sizes, so the inputs stop before the server would refuse. */
const MAX_LENGTH: Partial<Record<keyof Form, number>> = {
  external_no: 32,
  first_name: 100,
  last_name: 100,
  department: 64,
  reason: 1000,
};

type ServerErrors = Partial<Record<keyof Form, string>>;
type Problem = 'save' | 'offline' | 'forbidden' | 'server' | 'nothingChanged';

/** The first message of each field in a DRF 400 body. */
function serverErrors(body: unknown): ServerErrors {
  if (!body || typeof body !== 'object') return {};
  return Object.fromEntries(
    Object.entries(body as Record<string, unknown>).map(([key, value]) => [key, Array.isArray(value) ? String(value[0]) : String(value)]),
  );
}

/**
 * Add an employee (no `employee`) or change one. A change needs a reason,
 * which goes to the history; leaving is a change of status with a leave date.
 */
export default function EmployeeForm({ employee }: { employee?: Employee }) {
  const t = useTranslations('employees');
  const router = useRouter();
  const editing = Boolean(employee);
  const [form, setForm] = useState<Form>(() => (employee ? toForm(employee) : emptyForm()));
  const [errors, setErrors] = useState<FormErrors>({});
  const [server, setServer] = useState<ServerErrors>({});
  const [problem, setProblem] = useState<Problem | null>(null);
  const [busy, setBusy] = useState(false);
  const [departments, setDepartments] = useState<string[]>([]);

  useEffect(() => {
    api
      .GET('/api/v1/employees/departments/')
      .then(({ data }) => data && setDepartments(data))
      .catch(() => undefined); // suggestions only
  }, []);

  function set<K extends keyof Form>(key: K, value: Form[K]) {
    setForm((current) => ({ ...current, [key]: value }));
    setErrors((current) => ({ ...current, [key]: undefined }));
    setServer((current) => ({ ...current, [key]: undefined }));
  }

  function message(key: keyof Form): string | undefined {
    const local = errors[key];
    if (local) return t(`errors.${local}`);
    const remote = server[key];
    if (!remote) return undefined;
    // The server's own text is English; the two it says most have Albanian here,
    // matched on the exact text so any other error on those fields shows as sent.
    if (key === 'external_no' && remote === NUMBER_TAKEN_EN) return t('errors.numberTaken');
    if (key === 'reason' && remote === REASON_REQUIRED_EN) return t('errors.reasonRequired');
    return remote;
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setProblem(null);
    const found = checkForm(form, { editing });
    setErrors(found);
    if (Object.keys(found).length) return setProblem('save');

    let request;
    if (employee) {
      const patch = patchFrom(employee, form);
      if (!patch) return setProblem('nothingChanged');
      request = api.PATCH('/api/v1/employees/{id}/', { params: { path: { id: employee.id } }, body: patch });
    } else {
      request = api.POST('/api/v1/employees/', { body: toBody(form) });
    }
    setBusy(true);
    try {
      const { data, error, response } = await request;
      if (data) {
        router.push(`/employees/${data.id}`);
        router.refresh();
        return;
      }
      if (response.status === 400) {
        setServer(serverErrors(error));
        setProblem('save');
      } else if (response.status === 401) {
        // The session ended: sign in again and come back to this form.
        router.replace(loginUrl(window.location.pathname));
        return;
      } else setProblem(response.status === 403 ? 'forbidden' : 'server');
    } catch {
      setProblem('offline');
    }
    setBusy(false);
  }

  const field = (key: keyof Form) => ({
    name: key,
    label: t(`fields.${key}` as `fields.${'external_no'}`),
    error: Boolean(message(key)),
    helperText: message(key),
    fullWidth: true,
  });
  const limit = (key: keyof typeof MAX_LENGTH) => ({ htmlInput: { maxLength: MAX_LENGTH[key] } });
  const cancelHref = employee ? `/employees/${employee.id}` : '/employees';

  return (
    <Stack component="form" spacing={2.5} onSubmit={submit} noValidate>
      <PageHeader title={employee ? t('editTitle', { name: employee.full_name }) : t('newTitle')} />
      {problem && (
        <Alert severity={problem === 'nothingChanged' ? 'info' : 'error'} role="alert">
          {problem === 'nothingChanged' ? t('nothingChanged') : t(`errors.${problem}`)}
        </Alert>
      )}
      <Panel aria-label={t('details')}>
        <Stack spacing={2.5}>
          <TextField
            {...field('external_no')}
            value={form.external_no}
            onChange={(e) => set('external_no', e.target.value)}
            slotProps={limit('external_no')}
            helperText={message('external_no') ?? t('help.external_no')}
            required
            autoFocus={!editing}
            autoComplete="off"
          />
          <TextField
            {...field('first_name')}
            value={form.first_name}
            onChange={(e) => set('first_name', e.target.value)}
            slotProps={limit('first_name')}
            required
            autoComplete="off"
          />
          <TextField
            {...field('last_name')}
            value={form.last_name}
            onChange={(e) => set('last_name', e.target.value)}
            slotProps={limit('last_name')}
            autoComplete="off"
          />
          <Autocomplete
            freeSolo
            options={departments}
            value={form.department}
            onInputChange={(_, value) => set('department', value)}
            renderInput={(params) => (
              <TextField
                {...params}
                {...field('department')}
                helperText={message('department') ?? t('help.department')}
                slotProps={{
                  ...params.slotProps,
                  htmlInput: { ...params.slotProps.htmlInput, maxLength: MAX_LENGTH.department },
                }}
              />
            )}
          />
          <TextField
            {...field('hire_date')}
            type="date"
            value={form.hire_date}
            onChange={(e) => set('hire_date', e.target.value)}
            slotProps={{ inputLabel: { shrink: true } }}
          />
          <TextField
            {...field('status')}
            select
            value={form.status}
            onChange={(e) => {
              const status = e.target.value as Form['status'];
              set('status', status);
              // Only someone who left has a leave date: back to work clears it.
              if (status !== 'left') set('leave_date', '');
            }}
          >
            {STATUSES.map((status) => (
              <MenuItem key={status} value={status}>
                {t(`status.${status}`)}
              </MenuItem>
            ))}
          </TextField>
          {form.status === 'left' && (
          <TextField
            {...field('leave_date')}
            type="date"
            value={form.leave_date}
            onChange={(e) => set('leave_date', e.target.value)}
            helperText={message('leave_date') ?? t('help.leave_date')}
            slotProps={{ inputLabel: { shrink: true } }}
            required
          />
          )}
          <div>
            <FormControlLabel
              control={
                <Switch checked={form.is_shift_worker} onChange={(e) => set('is_shift_worker', e.target.checked)} />
              }
              label={t('fields.is_shift_worker')}
            />
            <FormHelperText sx={{ mt: 0 }}>{t('help.is_shift_worker')}</FormHelperText>
          </div>
          {editing && (
            <TextField
              name="reason"
              label={t('reason')}
              value={form.reason}
              onChange={(e) => set('reason', e.target.value)}
              slotProps={limit('reason')}
              error={Boolean(message('reason'))}
              helperText={message('reason') ?? t('reasonHelp')}
              required
              multiline
              minRows={2}
              fullWidth
            />
          )}
        </Stack>
      </Panel>
      <Stack direction={{ xs: 'column-reverse', sm: 'row' }} spacing={1.5} sx={{ justifyContent: 'flex-end' }}>
        <Button component={Link} href={cancelHref} size="large" sx={{ minHeight: 52 }}>
          {t('cancel')}
        </Button>
        <Button type="submit" variant="contained" size="large" disabled={busy} sx={{ minHeight: 52, minWidth: 160 }}>
          {busy ? t('saving') : t('save')}
        </Button>
      </Stack>
    </Stack>
  );
}
