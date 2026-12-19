'use client';

import type { FormEvent, ReactNode } from 'react';
import Link from 'next/link';
import { useTranslations } from 'next-intl';
import { Alert, Button, Stack } from '@mui/material';
import { PageHeader, Panel } from '@rbalukja15/ui-components';
import type { Problem } from '@/lib/settings/submit';

/** The shell of a settings form: title, problem banner, fields, and the Save/Cancel buttons. */
export default function FormFrame({
  title,
  subtitle,
  problem,
  busy,
  cancelHref,
  onSubmit,
  children,
  extraAction,
}: {
  title: string;
  subtitle?: string;
  problem: Problem | null;
  busy: boolean;
  cancelHref: string;
  onSubmit: (event: FormEvent) => void;
  children: ReactNode;
  extraAction?: ReactNode;
}) {
  const t = useTranslations('settings');
  return (
    <Stack component="form" spacing={2.5} onSubmit={onSubmit} noValidate>
      <PageHeader title={title} subtitle={subtitle} />
      {problem && (
        <Alert severity={problem === 'nothingChanged' ? 'info' : 'error'} role="alert">
          {problem === 'nothingChanged' ? t('nothingChanged') : t(`errors.${problem}`)}
        </Alert>
      )}
      <Panel aria-label={title}>
        <Stack spacing={2.5}>{children}</Stack>
      </Panel>
      <Stack direction={{ xs: 'column-reverse', sm: 'row' }} spacing={1.5} sx={{ justifyContent: 'flex-end' }}>
        {extraAction}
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
