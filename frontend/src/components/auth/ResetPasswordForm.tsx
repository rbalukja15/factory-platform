'use client';

import { useState, type FormEvent } from 'react';
import Link from 'next/link';
import { useTranslations } from 'next-intl';
import { Alert, Button, Stack } from '@mui/material';
import { PageHeader, Panel } from '@rbalukja15/ui-components';
import PasswordField from '@/components/auth/PasswordField';
import { api } from '@/lib/api/client';

type State =
  | { status: 'idle' | 'busy' | 'saved' | 'invalidLink' | 'throttled' | 'offline' | 'genericError' }
  // Django's own password rules, already in the request's language.
  | { status: 'weak'; messages: string[] };

/** From the emailed link: /reset-password?uid=…&token=… */
export default function ResetPasswordForm({ uid, token }: { uid: string; token: string }) {
  const t = useTranslations('auth');
  const [password, setPassword] = useState('');
  const [state, setState] = useState<State>(uid && token ? { status: 'idle' } : { status: 'invalidLink' });

  async function submit(event: FormEvent) {
    event.preventDefault();
    setState({ status: 'busy' });
    try {
      const { response, error } = await api.POST('/api/v1/auth/password-reset/confirm/', {
        body: { uid, token, new_password: password },
      });
      if (response.ok) return setState({ status: 'saved' });
      const weak = (error as { new_password?: unknown } | undefined)?.new_password;
      if (response.status === 400 && Array.isArray(weak)) return setState({ status: 'weak', messages: weak.map(String) });
      if (response.status === 400) return setState({ status: 'invalidLink' });
      setState({ status: response.status === 429 ? 'throttled' : 'genericError' });
    } catch {
      setState({ status: 'offline' });
    }
  }

  if (state.status === 'saved' || state.status === 'invalidLink') {
    const saved = state.status === 'saved';
    return (
      <Panel>
        <Stack spacing={2.5}>
          <PageHeader title={t('resetTitle')} sx={{ mb: 0 }} />
          <Alert severity={saved ? 'success' : 'warning'} role="status">
            {saved ? t('passwordSaved') : t('invalidLink')}
          </Alert>
          <Button
            component={Link}
            href={saved ? '/login' : '/forgot-password'}
            variant="contained"
            size="large"
            fullWidth
            sx={{ minHeight: 52 }}
          >
            {saved ? t('backToLogin') : t('requestNewLink')}
          </Button>
        </Stack>
      </Panel>
    );
  }

  return (
    <Panel>
      <Stack component="form" spacing={2.5} onSubmit={submit}>
        <PageHeader title={t('resetTitle')} subtitle={t('resetSubtitle')} sx={{ mb: 0 }} />
        {state.status === 'weak' && (
          <Alert severity="warning" role="alert">
            {state.messages.join(' ')}
          </Alert>
        )}
        {(state.status === 'throttled' || state.status === 'offline' || state.status === 'genericError') && (
          <Alert severity="error" role="alert">
            {t(state.status)}
          </Alert>
        )}
        <PasswordField
          label={t('newPassword')}
          name="new-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete="new-password"
          required
          autoFocus
          fullWidth
        />
        <Button
          type="submit"
          variant="contained"
          size="large"
          disabled={state.status === 'busy'}
          fullWidth
          sx={{ minHeight: 52 }}
        >
          {state.status === 'busy' ? t('saving') : t('savePassword')}
        </Button>
      </Stack>
    </Panel>
  );
}
