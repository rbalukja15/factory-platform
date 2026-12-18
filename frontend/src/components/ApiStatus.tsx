'use client';

import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { ListRow, Pill } from '@rbalukja15/ui-components';
import { api } from '@/lib/api/client';
import { toHealthStatus, type HealthStatus } from '@/lib/health';

/** Server reachability and the deployed commit, from GET /api/health. */
export default function ApiStatus() {
  const t = useTranslations('home');
  const [status, setStatus] = useState<HealthStatus>({ state: 'checking' });

  useEffect(() => {
    let cancelled = false;
    // A server that takes the connection but never answers would leave the
    // card on "checking" for minutes; after 5 s it counts as offline.
    api
      .GET('/api/health', { signal: AbortSignal.timeout(5000) })
      .then((result) => {
        if (!cancelled) setStatus(toHealthStatus(result));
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
