'use client';

import Link from 'next/link';
import { useLocale, useTranslations } from 'next-intl';
import { Add as AddIcon, ScheduleOutlined as ShiftIcon } from '@mui/icons-material';
import { Box, Button, Stack } from '@mui/material';
import { EmptyState, ListRow, PageHeader, Panel } from '@rbalukja15/ui-components';
import Loading from '@/components/settings/Loading';
import { useResource } from '@/components/settings/useResource';
import VersionPill from '@/components/settings/VersionPill';
import { periodText } from '@/components/settings/versionText';
import { api } from '@/lib/api/client';
import { useSession } from '@/lib/session';
import { durationText, groupVersions, hhmm, todayIn, versionState } from '@/lib/settings/versions';

/** Every shift, with its versions: the one in force, the planned ones, and the past ones. */
export default function ShiftTemplateList() {
  const t = useTranslations('settings');
  const tt = useTranslations('settings.templates');
  const locale = useLocale();
  const { user } = useSession();
  const today = todayIn(user.company?.timezone ?? 'Europe/Tirane');
  const { state, retry } = useResource((signal) => api.GET('/api/v1/settings/shift-templates/', { signal }), []);

  return (
    <Stack spacing={2.5}>
      <PageHeader
        title={tt('title')}
        subtitle={tt('subtitle')}
        actions={
          <Button component={Link} href="/settings/shift-templates/new" variant="contained" startIcon={<AddIcon />}>
            {tt('newShift')}
          </Button>
        }
      />
      <Loading state={state} retry={retry}>
        {(templates) =>
          templates.length === 0 ? (
            <EmptyState icon={<ShiftIcon />} title={tt('emptyTitle')} description={tt('emptyDescription')} />
          ) : (
            <>
              {groupVersions(templates, (v) => v.code).map(({ key, versions }) => {
                const name = locale === 'sq' ? versions[0].name_sq : versions[0].name_en || versions[0].name_sq;
                return (
                  <Panel
                    key={key}
                    title={`${key} · ${name}`}
                    icon={<ShiftIcon fontSize="inherit" />}
                    action={
                      <Button component={Link} href={`/settings/shift-templates/new/${encodeURIComponent(key)}`} startIcon={<AddIcon />}>
                        {t('newVersion')}
                      </Button>
                    }
                  >
                    <Box component="ul" sx={{ listStyle: 'none', m: 0, p: 0 }}>
                      {versions.map((v) => {
                        const state = versionState(v, today);
                        return (
                          <Box component="li" key={v.id}>
                            <ListRow
                              // A version that has not started can still be corrected.
                              href={state === 'planned' ? `/settings/shift-templates/${v.id}/edit` : undefined}
                              LinkComponent={Link}
                              primary={`${hhmm(v.start_time)}–${hhmm(v.end_time)}${v.crosses_midnight ? ` ${tt('nextDay')}` : ''}`}
                              meta={tt('paid', { time: durationText(v.paid_minutes) })}
                              secondary={`${periodText(v, locale, { from: t('from'), until: t('until') })}${v.is_active ? '' : ` · ${tt('notInUse')}`}`}
                              trailing={<VersionPill state={state} />}
                            />
                          </Box>
                        );
                      })}
                    </Box>
                  </Panel>
                );
              })}
            </>
          )
        }
      </Loading>
    </Stack>
  );
}
