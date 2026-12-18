import { Stack } from '@mui/material';
import { DnsOutlined as ServerIcon, FactoryOutlined as FactoryIcon } from '@mui/icons-material';
import { getTranslations } from 'next-intl/server';
import { EmptyState, PageHeader, Panel } from '@rbalukja15/ui-components';
import ApiStatus from '@/components/ApiStatus';

export default async function HomePage() {
  const t = await getTranslations('home');

  return (
    <Stack spacing={3}>
      <PageHeader title={t('title')} subtitle={t('subtitle')} />
      <Panel title={t('system')} icon={<ServerIcon fontSize="inherit" />}>
        <ApiStatus />
      </Panel>
      <EmptyState icon={<FactoryIcon />} title={t('emptyTitle')} description={t('emptyDescription')} />
    </Stack>
  );
}
