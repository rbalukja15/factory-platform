'use client';

import { useState, type FormEvent } from 'react';
import Link from 'next/link';
import { useTranslations } from 'next-intl';
import { Alert, Button, Link as MuiLink, Stack, TextField } from '@mui/material';
import { PageHeader, Panel } from '@rbalukja15/ui-components';
import { api } from '@/lib/api/client';

type State = 'idle' | 'busy' | 'sent' | 'throttled' | 'offline' | 'genericError';

export default function ForgotPasswordForm() {
  const t = useTranslations('auth');
  const [email, setEmail] = useState('');
  const [state, setState] = useState<State>('idle');

  async function submit(event: FormEvent) {
    event.preventDefault();
    setState('busy');
    try {
      const { response } = await api.POST('/api/v1/auth/password-reset/', { body: { email } });
      setState(response.ok ? 'sent' : response.status === 429 ? 'throttled' : 'genericError');
    } catch {
      setState('offline');
    }
  }

  return (
    <Panel>
      <Stack component="form" spacing={2.5} onSubmit={submit}>
        <PageHeader title={t('forgotTitle')} subtitle={t('forgotSubtitle')} sx={{ mb: 0 }} />
        {state === 'sent' ? (
          <Alert severity="success" role="status">
            {t('linkSent')}
          </Alert>
        ) : (
          <>
            {(state === 'throttled' || state === 'offline' || state === 'genericError') && (
              <Alert severity="error" role="alert">
                {t(state)}
              </Alert>
            )}
            <TextField
              label={t('email')}
              type="email"
              name="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoComplete="username"
              autoCapitalize="none"
              autoCorrect="off"
              spellCheck={false}
              slotProps={{ htmlInput: { inputMode: 'email' } }}
              required
              autoFocus
              fullWidth
            />
            <Button
              type="submit"
              variant="contained"
              size="large"
              disabled={state === 'busy'}
              fullWidth
              sx={{ minHeight: 52 }}
            >
              {state === 'busy' ? t('sending') : t('sendLink')}
            </Button>
          </>
        )}
        <MuiLink component={Link} href="/login" sx={{ alignSelf: 'center', py: 1 }}>
          {t('backToLogin')}
        </MuiLink>
      </Stack>
    </Panel>
  );
}
