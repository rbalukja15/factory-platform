'use client';

import Link from 'next/link';
import { useLocale, useTranslations } from 'next-intl';
import { Add as AddIcon, EventOutlined as HolidayIcon } from '@mui/icons-material';
import { Box, Button, Stack } from '@mui/material';
import { EmptyState, FilterChips, ListRow, PageHeader, Panel, Pill, useUrlState } from '@rbalukja15/ui-components';
import Loading from '@/components/settings/Loading';
import { useResource } from '@/components/settings/useResource';
import { api } from '@/lib/api/client';
import { formatDate } from '@/lib/employees/dates';
import { useSession } from '@/lib/session';
import { todayIn } from '@/lib/settings/versions';

/** The public holidays of one year, newest years on offer first. */
export default function HolidayList() {
  const t = useTranslations('settings.holidays');
  const locale = useLocale();
  const { user, can } = useSession();
  const thisYear = Number(todayIn(user.company?.timezone ?? 'Europe/Tirane').slice(0, 4));
  const [filters, setFilters] = useUrlState({ year: String(thisYear) });
  const year = Number(filters.year) || thisYear;
  const years = [thisYear - 1, thisYear, thisYear + 1].map(String);
  const { state, retry } = useResource((signal) => api.GET('/api/v1/holidays/', { params: { query: { year } }, signal }), [year]);
  const canEdit = can('manage_system');
  const weekday = new Intl.DateTimeFormat(locale, { weekday: 'long', timeZone: 'UTC' });

  return (
    <Stack spacing={2.5}>
      <PageHeader
        title={t('title')}
        subtitle={t('subtitle')}
        actions={
          canEdit && (
            <Button component={Link} href={`/settings/holidays/new?year=${year}`} variant="contained" startIcon={<AddIcon />}>
              {t('new')}
            </Button>
          )
        }
      />
      <FilterChips
        aria-label={t('year')}
        options={years.map((value) => ({ value, label: value }))}
        value={String(year)}
        onChange={(value) => setFilters({ year: value })}
      />
      <Loading state={state} retry={retry}>
        {(holidays) =>
          holidays.length === 0 ? (
            <EmptyState icon={<HolidayIcon />} title={t('emptyTitle', { year })} description={t('emptyDescription')} />
          ) : (
            <Panel aria-label={t('title')}>
              <Box component="ul" sx={{ listStyle: 'none', m: 0, p: 0 }}>
                {holidays.map((h) => (
                  <Box component="li" key={h.id}>
                    <ListRow
                      href={canEdit ? `/settings/holidays/${h.id}/edit?year=${year}` : undefined}
                      LinkComponent={Link}
                      primary={h.name}
                      meta={formatDate(h.date, locale)}
                      secondary={weekday.format(new Date(`${h.date}T00:00:00Z`))}
                      trailing={h.is_paid ? undefined : <Pill tone="warning">{t('unpaid')}</Pill>}
                    />
                  </Box>
                ))}
              </Box>
            </Panel>
          )
        }
      </Loading>
    </Stack>
  );
}
