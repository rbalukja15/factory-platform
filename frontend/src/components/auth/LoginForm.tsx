'use client';

import { useState, type FormEvent } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';
import { Alert, Button, Link as MuiLink, Stack, TextField } from '@mui/material';
import { PageHeader, Panel } from '@rbalukja15/ui-components';
import PasswordField from '@/components/auth/PasswordField';
import { api } from '@/lib/api/client';
import { setLocale } from '@/i18n/actions';

type Problem = 'wrongCredentials' | 'throttled' | 'offline' | 'genericError';

export default function LoginForm({ next }: { next: string }) {
  const t = useTranslations('auth');
  const locale = useLocale();
  const router = useRouter();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<Problem | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setProblem(null);
    try {
      const { data, response } = await api.POST('/api/v1/auth/login/', { body: { email, password } });
      if (data) {
        if (data.language && data.language !== locale) await setLocale(data.language);
        router.replace(next);
        router.refresh();
        return;
      }
      setProblem(response.status === 400 ? 'wrongCredentials' : response.status === 429 ? 'throttled' : 'genericError');
    } catch {
      setProblem('offline');
    }
    setBusy(false);
  }

  return (
    <Panel>
      <Stack component="form" spacing={2.5} onSubmit={submit} noValidate={false}>
        <PageHeader title={t('loginTitle')} subtitle={t('loginSubtitle')} sx={{ mb: 0 }} />
        {problem && (
          <Alert severity={problem === 'wrongCredentials' ? 'warning' : 'error'} role="alert">
            {t(problem)}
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
        <PasswordField
          label={t('password')}
          name="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete="current-password"
          required
          fullWidth
        />
        <Button type="submit" variant="contained" size="large" disabled={busy} fullWidth sx={{ minHeight: 52 }}>
          {busy ? t('loggingIn') : t('login')}
        </Button>
        <MuiLink component={Link} href="/forgot-password" sx={{ alignSelf: 'center', py: 1 }}>
          {t('forgotLink')}
        </MuiLink>
      </Stack>
    </Panel>
  );
}
