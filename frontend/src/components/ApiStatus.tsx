'use client';

import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { ListRow, Pill } from '@rbalukja15/ui-components';
import { api } from '@/lib/api/client';

type Status =
  | { state: 'checking' }
  | { state: 'online'; sha: string }
  // The server answered 503: it runs, but its database does not.
  | { state: 'databaseDown'; sha: string }
  | { state: 'offline' };

/** Server reachability and the deployed commit, from GET /api/health. */
export default function ApiStatus() {
  const t = useTranslations('home');
  const [status, setStatus] = useState<Status>({ state: 'checking' });

  useEffect(() => {
    let cancelled = false;
    // A server that takes the connection but never answers would leave the
    // card on "checking" for minutes; after 5 s it counts as offline.
    api
      .GET('/api/health', { signal: AbortSignal.timeout(5000) })
      .then(({ data, error, response }) => {
        if (cancelled) return;
        if (data?.status === 'ok') setStatus({ state: 'online', sha: data.sha });
        else if (response.status === 503 && error) setStatus({ state: 'databaseDown', sha: error.sha });
        else setStatus({ state: 'offline' });
      })
      .catch(() => {
        if (!cancelled) setStatus({ state: 'offline' });
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <>
      <ListRow
        primary={t('server')}
        trailing={
          status.state === 'checking' ? (
            t('checking')
          ) : status.state === 'online' ? (
            <Pill tone="success">{t('online')}</Pill>
          ) : status.state === 'databaseDown' ? (
            <Pill tone="warning">{t('databaseDown')}</Pill>
          ) : (
            <Pill tone="error">{t('offline')}</Pill>
          )
        }
      />
      {(status.state === 'online' || status.state === 'databaseDown') && (
        <ListRow primary={t('version')} trailing={status.sha} />
      )}
    </>
  );
}
