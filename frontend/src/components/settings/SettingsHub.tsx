'use client';

import Link from 'next/link';
import { useTranslations } from 'next-intl';
import { EventOutlined as HolidayIcon, SensorsOutlined as DeviceIcon, ScheduleOutlined as ShiftIcon, TuneOutlined as TuneIcon } from '@mui/icons-material';
import { Box, Stack } from '@mui/material';
import { ListRow, PageHeader, Panel } from '@rbalukja15/ui-components';

const SECTIONS = [
  { href: '/settings/shift-templates', key: 'shiftTemplates', icon: <ShiftIcon fontSize="small" /> },
  { href: '/settings/detection', key: 'detection', icon: <TuneIcon fontSize="small" /> },
  { href: '/settings/holidays', key: 'holidays', icon: <HolidayIcon fontSize="small" /> },
  { href: '/settings/devices', key: 'devices', icon: <DeviceIcon fontSize="small" /> },
] as const;

/** The front page of Settings: one row per kind of setting. */
export default function SettingsHub() {
  const t = useTranslations('settings');
  return (
    <Stack spacing={2.5}>
      <PageHeader title={t('title')} subtitle={t('subtitle')} />
      <Panel aria-label={t('title')}>
        <Box component="ul" sx={{ listStyle: 'none', m: 0, p: 0 }}>
          {SECTIONS.map((section) => (
            <Box component="li" key={section.key}>
              <ListRow
                href={section.href}
                LinkComponent={Link}
                leading={section.icon}
                leadingWidth={32}
                primary={t(`hub.${section.key}.title`)}
                secondary={t(`hub.${section.key}.description`)}
              />
            </Box>
          ))}
        </Box>
      </Panel>
    </Stack>
  );
}
