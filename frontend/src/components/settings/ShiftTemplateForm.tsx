'use client';

import { useState, type FormEvent } from 'react';
import { useRouter } from 'next/navigation';
import { useTranslations } from 'next-intl';
import { FormControlLabel, FormHelperText, Switch, TextField } from '@mui/material';
import FormFrame from '@/components/settings/FormFrame';
import { fieldMessage } from '@/components/settings/messages';
import ReasonField from '@/components/settings/ReasonField';
import { useSend } from '@/components/settings/useSend';
import { api } from '@/lib/api/client';
import {
  changedFields,
  checkTemplate,
  emptyTemplateForm,
  templateBody,
  templateToForm,
  type FormErrors,
  type ShiftTemplate,
  type TemplateForm,
} from '@/lib/settings/forms';
import { dayAfter, todayIn } from '@/lib/settings/versions';
import { useSession } from '@/lib/session';

/** What the form is for: a brand-new shift, a new version of one, or fixing a version not yet started. */
export type TemplateMode =
  | { kind: 'newShift' }
  | { kind: 'newVersion'; base: ShiftTemplate }
  | { kind: 'correct'; version: ShiftTemplate };

const LIST = '/settings/shift-templates';

export default function ShiftTemplateForm({ mode }: { mode: TemplateMode }) {
  const t = useTranslations('settings');
  const tt = useTranslations('settings.templates');
  const router = useRouter();
  const { user } = useSession();
  const tomorrow = dayAfter(todayIn(user.company?.timezone ?? 'Europe/Tirane'));
  const correcting = mode.kind === 'correct';
  const [form, setForm] = useState<TemplateForm>(() =>
    mode.kind === 'correct'
      ? templateToForm(mode.version)
      : mode.kind === 'newVersion'
        ? templateToForm(mode.base, tomorrow)
        : { ...emptyTemplateForm(), effective_from: tomorrow },
  );
  const [errors, setErrors] = useState<FormErrors<TemplateForm>>({});
  const { send, busy, problem, setProblem, server, clearServer } = useSend();

  function set<K extends keyof TemplateForm>(key: K, value: TemplateForm[K]) {
    setForm((current) => ({ ...current, [key]: value }));
    setErrors((current) => ({ ...current, [key]: undefined }));
    clearServer(key);
  }
  const message = (key: keyof TemplateForm) => fieldMessage(t, errors[key], server[key]);

  function done() {
    router.push(LIST);
    router.refresh();
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const found = checkTemplate(form, { reasonRequired: correcting });
    setErrors(found);
    if (Object.keys(found).length) return setProblem('save');
    const body = templateBody(form);
    if (mode.kind === 'correct') {
      const original = templateBody(templateToForm(mode.version));
      const patch = changedFields(original, body);
      if (!patch) return setProblem('nothingChanged');
      const id = mode.version.id;
      return send(
        () => api.PATCH('/api/v1/settings/shift-templates/{id}/', { params: { path: { id } }, body: { ...patch, reason: form.reason.trim() } }),
        done,
      );
    }
    return send(
      () => api.POST('/api/v1/settings/shift-templates/', { body: { ...body, ...(form.reason.trim() ? { reason: form.reason.trim() } : {}) } }),
      done,
    );
  }

  const field = (key: keyof TemplateForm) => ({
    name: key,
    label: tt(`fields.${key}` as 'fields.code'),
    error: Boolean(message(key)),
    helperText: message(key),
    fullWidth: true,
  });
  const title =
    mode.kind === 'newShift'
      ? tt('newShift')
      : mode.kind === 'newVersion'
        ? tt('newVersion', { code: mode.base.code })
        : tt('correct', { code: mode.version.code });

  return (
    <FormFrame title={title} subtitle={mode.kind === 'newVersion' ? tt('newVersionHelp') : undefined} problem={problem} busy={busy} cancelHref={LIST} onSubmit={submit}>
      {mode.kind === 'newShift' && (
        <TextField
          {...field('code')}
          value={form.code}
          onChange={(e) => set('code', e.target.value.toUpperCase())}
          slotProps={{ htmlInput: { maxLength: 8 } }}
          helperText={message('code') ?? tt('help.code')}
          required
          autoFocus
          autoComplete="off"
        />
      )}
      <TextField {...field('name_sq')} value={form.name_sq} onChange={(e) => set('name_sq', e.target.value)} slotProps={{ htmlInput: { maxLength: 64 } }} required autoComplete="off" />
      <TextField {...field('name_en')} value={form.name_en} onChange={(e) => set('name_en', e.target.value)} slotProps={{ htmlInput: { maxLength: 64 } }} autoComplete="off" />
      <TextField
        {...field('start_time')}
        type="time"
        value={form.start_time}
        onChange={(e) => set('start_time', e.target.value)}
        slotProps={{ inputLabel: { shrink: true } }}
        required
      />
      <TextField
        {...field('end_time')}
        type="time"
        value={form.end_time}
        onChange={(e) => set('end_time', e.target.value)}
        helperText={message('end_time') ?? tt('help.end_time')}
        slotProps={{ inputLabel: { shrink: true } }}
        required
      />
      <TextField
        {...field('paid_minutes')}
        type="number"
        value={form.paid_minutes}
        onChange={(e) => set('paid_minutes', e.target.value)}
        helperText={message('paid_minutes') ?? tt('help.paid_minutes')}
        slotProps={{ htmlInput: { min: 0, max: 1440, step: 1, inputMode: 'numeric' } }}
        required
      />
      <div>
        <FormControlLabel control={<Switch checked={form.is_active} onChange={(e) => set('is_active', e.target.checked)} />} label={tt('fields.is_active')} />
        <FormHelperText sx={{ mt: 0 }}>{tt('help.is_active')}</FormHelperText>
      </div>
      <TextField
        {...field('effective_from')}
        type="date"
        value={form.effective_from}
        onChange={(e) => set('effective_from', e.target.value)}
        helperText={message('effective_from') ?? t('help.effectiveFrom')}
        slotProps={{ inputLabel: { shrink: true }, htmlInput: correcting ? { min: tomorrow } : undefined }}
        required
      />
      <ReasonField value={form.reason} onChange={(v) => set('reason', v)} required={correcting} error={message('reason')} />
    </FormFrame>
  );
}
