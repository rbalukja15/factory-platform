'use client';

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react';
import { useRouter } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';
import { CloudOffOutlined as OfflineIcon } from '@mui/icons-material';
import { Box } from '@mui/material';
import { EmptyState, PageSkeleton } from '@rbalukja15/ui-components';
import { api } from '@/lib/api/client';
import type { components } from '@/lib/api/schema';
import { loginUrl } from '@/lib/auth';
import { setLocale } from '@/i18n/actions';

export type Me = components['schemas']['Me'];
export type Capability = components['schemas']['CapabilitiesEnum'];
export type Language = components['schemas']['LanguageEnum'];

interface Session {
  user: Me;
  can: (capability: Capability) => boolean;
  setLanguage: (language: Language) => Promise<void>;
  /** False when the server didn't confirm it: the session may still be valid. */
  logout: () => Promise<boolean>;
}

const SessionContext = createContext<Session | null>(null);

/** The signed-in user. Only inside the (app) pages, which wait for it. */
export function useSession(): Session {
  const session = useContext(SessionContext);
  if (!session) throw new Error('useSession() outside <SessionProvider>');
  return session;
}

type State = { status: 'loading' } | { status: 'offline' } | { status: 'ready'; user: Me };

/**
 * Loads GET /api/v1/auth/me once and holds the app until it answers. No
 * session (403) goes to /login and comes back here afterwards. The pages
 * below never render for a signed-out browser.
 */
export function SessionProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const locale = useLocale();
  const t = useTranslations('auth');
  const [state, setState] = useState<State>({ status: 'loading' });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    api
      .GET('/api/v1/auth/me/', { signal: AbortSignal.timeout(10000) })
      .then(({ data, response }) => {
        if (cancelled) return;
        if (data) setState({ status: 'ready', user: data });
        else if (response.status === 401 || response.status === 403)
          router.replace(loginUrl(window.location.pathname + window.location.search));
        else setState({ status: 'offline' });
      })
      .catch(() => {
        if (!cancelled) setState({ status: 'offline' });
      });
    return () => {
      cancelled = true;
    };
    // Once per mount (and per retry), not on every navigation: the session
    // outlives page changes, and Django still checks every API call.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [attempt]);

  // The app speaks the user's language, on every device they sign in from.
  const userLanguage = state.status === 'ready' ? state.user.language : undefined;
  useEffect(() => {
    if (userLanguage && userLanguage !== locale) {
      setLocale(userLanguage).then(() => router.refresh());
    }
  }, [userLanguage, locale, router]);

  const setLanguage = useCallback(
    async (language: Language) => {
      const { data } = await api.PATCH('/api/v1/auth/me/', { body: { language } }).catch(() => ({ data: undefined }));
      // Not saved (offline, session gone): stay as is rather than switch until the next load.
      if (!data) return;
      setState({ status: 'ready', user: data });
      await setLocale(language);
      router.refresh();
    },
    [router],
  );

  const logout = useCallback(async () => {
    const result = await api.POST('/api/v1/auth/logout/').catch(() => undefined);
    // On a shared phone, "signed out" must be true: stay here unless Django confirmed it.
    if (!result?.response.ok) return false;
    // Leaving the (app) pages unmounts this provider and everything it held.
    router.replace('/login');
    router.refresh();
    return true;
  }, [router]);

  if (state.status === 'offline') {
    return (
      <Box sx={{ p: 3 }}>
        <EmptyState
          icon={<OfflineIcon />}
          title={t('offline')}
          actionLabel={t('retry')}
          onAction={() => {
            setState({ status: 'loading' });
            setAttempt((n) => n + 1);
          }}
        />
      </Box>
    );
  }
  if (state.status === 'loading') {
    return (
      <Box sx={{ p: 3 }}>
        <PageSkeleton label={t('loading')} />
      </Box>
    );
  }

  const user = state.user;
  const session: Session = {
    user,
    can: (capability) => user.capabilities.includes(capability),
    setLanguage,
    logout,
  };
  return <SessionContext.Provider value={session}>{children}</SessionContext.Provider>;
}
