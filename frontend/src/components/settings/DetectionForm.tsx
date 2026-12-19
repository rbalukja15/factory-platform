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
  checkDetection,
  DETECTION_MAX,
  DETECTION_NUMBERS,
  DETECTION_SWITCHES,
  detectionBody,
  detectionToForm,
  type DetectionForm as Form,
  type DetectionSettings,
  type FormErrors,
} from '@/lib/settings/forms';
import { dayAfter, todayIn } from '@/lib/settings/versions';
import { useSession } from '@/lib/session';

export type DetectionMode =
  | { kind: 'newVersion'; base?: DetectionSettings }
  | { kind: 'correct'; version: DetectionSettings };

const LIST = '/settings/detection';

export default function DetectionForm({ mode }: { mode: DetectionMode }) {
  const t = useTranslations('settings');
  const td = useTranslations('settings.detection');
  const router = useRouter();
  const { user } = useSession();
  const tomorrow = dayAfter(todayIn(user.company?.timezone ?? 'Europe/Tirane'));
  const correcting = mode.kind === 'correct';
  const [form, setForm] = useState<Form>(() =>
    mode.kind === 'correct' ? detectionToForm(mode.version, mode.version.effective_from) : detectionToForm(mode.base, tomorrow),
  );
  const [errors, setErrors] = useState<FormErrors<Form>>({});
  const { send, busy, problem, setProblem, server, clearServer } = useSend();

  function set<K extends keyof Form>(key: K, value: Form[K]) {
    setForm((current) => ({ ...current, [key]: value }));
    setErrors((current) => ({ ...current, [key]: undefined }));
    clearServer(key);
  }
  const message = (key: keyof Form) => fieldMessage(t, errors[key], server[key]);

  function done() {
    router.push(LIST);
    router.refresh();
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const found = checkDetection(form, { reasonRequired: correcting });
    setErrors(found);
    if (Object.keys(found).length) return setProblem('save');
    const body = detectionBody(form);
    if (mode.kind === 'correct') {
      const patch = changedFields(detectionBody(detectionToForm(mode.version, mode.version.effective_from)), body);
      if (!patch) return setProblem('nothingChanged');
      const id = mode.version.id;
      return send(
        () => api.PATCH('/api/v1/settings/detection/{id}/', { params: { path: { id } }, body: { ...patch, reason: form.reason.trim() } }),
        done,
      );
    }
    return send(
      () => api.POST('/api/v1/settings/detection/', { body: { ...body, ...(form.reason.trim() ? { reason: form.reason.trim() } : {}) } }),
      done,
    );
  }

  return (
    <FormFrame
      title={correcting ? td('correct') : td('newVersion')}
      subtitle={correcting ? undefined : td('newVersionHelp')}
      problem={problem}
      busy={busy}
      cancelHref={LIST}
      onSubmit={submit}
    >
      {DETECTION_NUMBERS.map((name) => (
        <TextField
          key={name}
          name={name}
          label={td(`fields.${name}`)}
          type="number"
          value={form[name]}
          onChange={(e) => set(name, e.target.value)}
          error={Boolean(message(name))}
          helperText={message(name) ?? td(`help.${name}`)}
          slotProps={{ htmlInput: { min: 0, max: DETECTION_MAX[name], step: 1, inputMode: 'numeric' } }}
          fullWidth
          required
        />
      ))}
      {DETECTION_SWITCHES.map((name) => (
        <div key={name}>
          <FormControlLabel control={<Switch checked={form[name]} onChange={(e) => set(name, e.target.checked)} />} label={td(`fields.${name}`)} />
          <FormHelperText sx={{ mt: 0 }}>{td(`help.${name}`)}</FormHelperText>
        </div>
      ))}
      <TextField
        name="effective_from"
        label={td('fields.effective_from')}
        type="date"
        value={form.effective_from}
        onChange={(e) => set('effective_from', e.target.value)}
        error={Boolean(message('effective_from'))}
        helperText={message('effective_from') ?? t('help.effectiveFrom')}
        slotProps={{ inputLabel: { shrink: true }, htmlInput: correcting ? { min: tomorrow } : undefined }}
        fullWidth
        required
      />
      <ReasonField value={form.reason} onChange={(v) => set('reason', v)} required={correcting} error={message('reason')} />
    </FormFrame>
  );
}
