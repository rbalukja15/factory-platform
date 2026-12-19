'use client';

import type { ReactNode } from 'react';
import { useTranslations } from 'next-intl';
import { CloudOffOutlined as OfflineIcon, SearchOffOutlined as NotFoundIcon } from '@mui/icons-material';
import { EmptyState, PageSkeleton } from '@rbalukja15/ui-components';
import type { Resource } from '@/components/settings/useResource';

/** What to show until a resource is ready: skeleton, "offline, retry", or "not found". */
export default function Loading<T>({
  state,
  retry,
  children,
}: {
  state: Resource<T>;
  retry: () => void;
  children: (data: T) => ReactNode;
}) {
  const t = useTranslations('settings');
  if (state.status === 'loading') return <PageSkeleton label={t('loading')} />;
  if (state.status === 'notFound') return <EmptyState icon={<NotFoundIcon />} title={t('notFound')} />;
  if (state.status === 'offline')
    return <EmptyState icon={<OfflineIcon />} title={t('errors.offline')} actionLabel={t('retry')} onAction={retry} />;
  if (state.status === 'ready') return <>{children(state.data)}</>;
  return null;
}
