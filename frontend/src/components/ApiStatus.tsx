'use client';

import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { ListRow, Pill } from '@rbalukja15/ui-components';
import { api } from '@/lib/api/client';

type Status = { state: 'checking' } | { state: 'online'; sha: string } | { state: 'offline' };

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
      .then(({ data }) => {
        if (!cancelled) setStatus(data?.status === 'ok' ? { state: 'online', sha: data.sha } : { state: 'offline' });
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
          ) : (
            <Pill tone="error">{t('offline')}</Pill>
          )
        }
      />
      {status.state === 'online' && <ListRow primary={t('version')} trailing={status.sha} />}
    </>
  );
}
