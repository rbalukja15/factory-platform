'use client';

import type { ReactNode } from 'react';
import { useTranslations } from 'next-intl';
import { LockOutlined as LockIcon } from '@mui/icons-material';
import { EmptyState } from '@rbalukja15/ui-components';
import { useSession } from '@/lib/session';

/** Settings are the admin's (spec section 9); Django refuses everyone else anyway. */
export default function AdminOnly({ children }: { children: ReactNode }) {
  const t = useTranslations('settings');
  const { can } = useSession();
  return can('manage_system') ? <>{children}</> : <EmptyState icon={<LockIcon />} title={t('forbidden')} />;
}
