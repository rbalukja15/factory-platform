'use client';

import { useTranslations } from 'next-intl';
import { SensorsOutlined as DeviceIcon } from '@mui/icons-material';
import { Box, Stack } from '@mui/material';
import { EmptyState, PageHeader, Panel, StatTile } from '@rbalukja15/ui-components';
import Loading from '@/components/settings/Loading';
import { useResource } from '@/components/settings/useResource';
import { api } from '@/lib/api/client';
import { lastSeen } from '@/lib/settings/devices';

/** Is each terminal reaching us? Last event, events today and in all, last backfill. */
export default function DeviceHealth() {
  const t = useTranslations('settings');
  const td = useTranslations('settings.devices');
  const { state, retry } = useResource((signal) => api.GET('/api/v1/devices/', { signal }), []);

  const ago = (iso: string | null) => {
    const seen = lastSeen(iso);
    return seen.kind === 'never' ? td('never') : td(`ago.${seen.kind}`, { n: seen.n });
  };

  return (
    <Stack spacing={2.5}>
      <PageHeader title={td('title')} subtitle={td('subtitle')} />
      <Loading state={state} retry={retry}>
        {(devices) =>
          devices.length === 0 ? (
            <EmptyState icon={<DeviceIcon />} title={td('emptyTitle')} description={td('emptyDescription')} />
          ) : (
            devices.map((device) => (
              <Panel
                key={device.id}
                title={[device.name, device.model, device.is_active ? '' : td('off')].filter(Boolean).join(' · ')}
                icon={<DeviceIcon fontSize="inherit" />}
              >
                <Box
                  sx={{ display: 'grid', gap: 1.5, gridTemplateColumns: { xs: '1fr 1fr', md: 'repeat(4, 1fr)' } }}
                  aria-label={t('hub.devices.title')}
                >
                  <StatTile label={td('lastEvent')} value={ago(device.last_event_at)} />
                  <StatTile label={td('eventsToday')} value={device.events_today} />
                  <StatTile label={td('eventsTotal')} value={device.events_total} />
                  <StatTile label={td('lastBackfill')} value={ago(device.last_backfill_at)} />
                </Box>
              </Panel>
            ))
          )
        }
      </Loading>
    </Stack>
  );
}
