'use client';

import { useState, type FormEvent } from 'react';
import { useRouter } from 'next/navigation';
import { useTranslations } from 'next-intl';
import { Button, FormControlLabel, FormHelperText, Switch, TextField } from '@mui/material';
import FormFrame from '@/components/settings/FormFrame';
import { fieldMessage } from '@/components/settings/messages';
import ReasonField from '@/components/settings/ReasonField';
import { useSend } from '@/components/settings/useSend';
import { api } from '@/lib/api/client';
import {
  changedFields,
  checkHoliday,
  emptyHolidayForm,
  holidayBody,
  holidayToForm,
  type FormErrors,
  type Holiday,
  type HolidayForm as Form,
} from '@/lib/settings/forms';

/** Add a holiday (no `holiday`) or change or remove one. Changing and removing need a reason. */
export default function HolidayForm({ holiday, year }: { holiday?: Holiday; year?: number }) {
  const t = useTranslations('settings');
  const th = useTranslations('settings.holidays');
  const router = useRouter();
  const editing = Boolean(holiday);
  const [form, setForm] = useState<Form>(() => (holiday ? holidayToForm(holiday) : { ...emptyHolidayForm(), date: year ? `${year}-01-01` : '' }));
  const [errors, setErrors] = useState<FormErrors<Form>>({});
  const { send, busy, problem, setProblem, server, clearServer } = useSend();
  const list = `/settings/holidays${year ? `?year=${year}` : ''}`;

  function set<K extends keyof Form>(key: K, value: Form[K]) {
    setForm((current) => ({ ...current, [key]: value }));
    setErrors((current) => ({ ...current, [key]: undefined }));
    clearServer(key);
  }
  const message = (key: keyof Form) => fieldMessage(t, errors[key], server[key]);

  function done() {
    router.push(list);
    router.refresh();
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const found = checkHoliday(form, { reasonRequired: editing });
    setErrors(found);
    if (Object.keys(found).length) return setProblem('save');
    const body = holidayBody(form);
    if (holiday) {
      const patch = changedFields(holidayBody(holidayToForm(holiday)), body);
      if (!patch) return setProblem('nothingChanged');
      return send(
        () => api.PATCH('/api/v1/holidays/{id}/', { params: { path: { id: holiday.id } }, body: { ...patch, reason: form.reason.trim() } }),
        done,
      );
    }
    return send(
      () => api.POST('/api/v1/holidays/', { body: { ...body, ...(form.reason.trim() ? { reason: form.reason.trim() } : {}) } }),
      done,
    );
  }

  function remove() {
    if (!holiday) return;
    if (!form.reason.trim()) {
      setErrors((current) => ({ ...current, reason: 'reasonRequired' }));
      return setProblem('save');
    }
    return send(
      () => api.DELETE('/api/v1/holidays/{id}/', { params: { path: { id: holiday.id }, query: { reason: form.reason.trim() } } }),
      done,
    );
  }

  return (
    <FormFrame
      title={holiday ? th('edit', { name: holiday.name }) : th('new')}
      problem={problem}
      busy={busy}
      cancelHref={list}
      onSubmit={submit}
      extraAction={
        holiday && (
          <Button color="error" size="large" onClick={remove} disabled={busy} sx={{ minHeight: 52 }}>
            {th('remove')}
          </Button>
        )
      }
    >
      <TextField
        name="date"
        label={th('fields.date')}
        type="date"
        value={form.date}
        onChange={(e) => set('date', e.target.value)}
        error={Boolean(message('date'))}
        helperText={message('date')}
        slotProps={{ inputLabel: { shrink: true } }}
        required
        fullWidth
      />
      <TextField
        name="name"
        label={th('fields.name')}
        value={form.name}
        onChange={(e) => set('name', e.target.value)}
        error={Boolean(message('name'))}
        helperText={message('name')}
        slotProps={{ htmlInput: { maxLength: 100 } }}
        required
        fullWidth
        autoComplete="off"
      />
      <div>
        <FormControlLabel control={<Switch checked={form.is_paid} onChange={(e) => set('is_paid', e.target.checked)} />} label={th('fields.is_paid')} />
        <FormHelperText sx={{ mt: 0 }}>{th('help.is_paid')}</FormHelperText>
      </div>
      <ReasonField value={form.reason} onChange={(v) => set('reason', v)} required={editing} error={message('reason')} />
    </FormFrame>
  );
}
