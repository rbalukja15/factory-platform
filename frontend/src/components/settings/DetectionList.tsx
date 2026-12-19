'use client';

import Link from 'next/link';
import { useLocale, useTranslations } from 'next-intl';
import { Add as AddIcon, TuneOutlined as TuneIcon } from '@mui/icons-material';
import { Box, Button, Stack } from '@mui/material';
import { EmptyState, ListRow, PageHeader, Panel, SummaryList } from '@rbalukja15/ui-components';
import Loading from '@/components/settings/Loading';
import { useResource } from '@/components/settings/useResource';
import VersionPill from '@/components/settings/VersionPill';
import { periodText } from '@/components/settings/versionText';
import { api } from '@/lib/api/client';
import { useSession } from '@/lib/session';
import { DETECTION_NUMBERS } from '@/lib/settings/forms';
import { durationText, todayIn, versionState } from '@/lib/settings/versions';

/** The tolerances in force, and every version behind them. */
export default function DetectionList() {
  const t = useTranslations('settings');
  const td = useTranslations('settings.detection');
  const locale = useLocale();
  const { user } = useSession();
  const today = todayIn(user.company?.timezone ?? 'Europe/Tirane');
  const { state, retry } = useResource((signal) => api.GET('/api/v1/settings/detection/', { signal }), []);

  return (
    <Stack spacing={2.5}>
      <PageHeader
        title={td('title')}
        subtitle={td('subtitle')}
        actions={
          state.status === 'ready' && (
            <Button
              component={Link}
              href="/settings/detection/new"
              variant="contained"
              startIcon={<AddIcon />}
            >
              {t('newVersion')}
            </Button>
          )
        }
      />
      <Loading state={state} retry={retry}>
        {(versions) => {
          const newestFirst = [...versions].sort((a, b) => b.effective_from.localeCompare(a.effective_from));
          const inForce = newestFirst.find((v) => versionState(v, today) === 'current');
          if (versions.length === 0)
            return <EmptyState icon={<TuneIcon />} title={td('emptyTitle')} description={td('emptyDescription')} />;
          return (
            <>
              {inForce && (
                <Panel title={td('inForce')} icon={<TuneIcon fontSize="inherit" />}>
                  <SummaryList
                    items={[
                      ...DETECTION_NUMBERS.map((name) => ({ label: td(`fields.${name}`), value: durationText(inForce[name] ?? 0) })),
                      { label: td('fields.allow_doubles'), value: inForce.allow_doubles ? t('yes') : t('no') },
                      { label: td('fields.use_104_as_fallback'), value: inForce.use_104_as_fallback ? t('yes') : t('no') },
                    ]}
                  />
                </Panel>
              )}
              <Panel title={td('versions')}>
                <Box component="ul" sx={{ listStyle: 'none', m: 0, p: 0 }}>
                  {newestFirst.map((v) => {
                    const s = versionState(v, today);
                    return (
                      <Box component="li" key={v.id}>
                        <ListRow
                          href={s === 'planned' ? `/settings/detection/${v.id}/edit` : undefined}
                          LinkComponent={Link}
                          primary={periodText(v, locale, { from: t('from'), until: t('until') })}
                          trailing={<VersionPill state={s} />}
                        />
                      </Box>
                    );
                  })}
                </Box>
              </Panel>
            </>
          );
        }}
      </Loading>
    </Stack>
  );
}
