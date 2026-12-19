'use client';

import { useEffect, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { HistoryOutlined as HistoryIcon } from '@mui/icons-material';
import { Box, Button, Typography } from '@mui/material';
import { ListRow, Panel } from '@rbalukja15/ui-components';
import { api } from '@/lib/api/client';
import type { components } from '@/lib/api/schema';
import { formatDate, formatDateTime } from '@/lib/employees/dates';
import { changesOf, type Change } from '@/lib/employees/history';

type Entry = components['schemas']['AuditLog'];

const ACTIONS = ['create', 'update', 'correct'] as const;
const isKnownAction = (action: string): action is (typeof ACTIONS)[number] => (ACTIONS as readonly string[]).includes(action);

/** Who changed what and why, newest first, from the audit log. */
export default function EmployeeHistory({ employeeId, version }: { employeeId: string; version: string }) {
  const t = useTranslations('employees');
  const locale = useLocale();
  const [entries, setEntries] = useState<Entry[] | null>(null);
  const [next, setNext] = useState<number | null>(null);
  const [failed, setFailed] = useState(false);

  function fetchPage(page?: number) {
    return api
      .GET('/api/v1/audit/', {
        params: { query: { object_type: 'people.employee', object_id: employeeId, page } },
      })
      .then(({ data }) => data)
      .catch(() => undefined);
  }

  function apply(data: Awaited<ReturnType<typeof fetchPage>>, append: boolean) {
    if (!data) return setFailed(true);
    setFailed(false);
    setEntries((current) => {
      const kept = append ? (current ?? []) : [];
      // Pages can overlap when entries are added meanwhile: show each entry once.
      return [...kept, ...data.results.filter((r) => !kept.some((e) => e.id === r.id))];
    });
    const nextPage = data.next ? new URL(data.next).searchParams.get('page') : null;
    setNext(nextPage ? Number(nextPage) : null);
  }

  useEffect(() => {
    let cancelled = false;
    fetchPage().then((data) => !cancelled && apply(data, false));
    return () => {
      cancelled = true;
    };
    // Reloads when the record changes (its updated_at), not on every render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [employeeId, version]);

  function show(change: Change, value: unknown): string {
    if (value === null || value === undefined || value === '') return t('empty');
    if (typeof value === 'boolean') return value ? t('yes') : t('no');
    if (change.field === 'status') return t(`status.${value as 'active'}`);
    if (change.field === 'hire_date' || change.field === 'leave_date') return formatDate(String(value), locale);
    return String(value);
  }

  return (
    <Panel title={t('history')} icon={<HistoryIcon fontSize="inherit" />}>
      {failed && <Typography role="alert" color="error">{t('errors.offline')}</Typography>}
      {entries?.length === 0 && <Typography color="text.secondary">{t('noHistory')}</Typography>}
      {entries && entries.length > 0 && (
        <Box component="ul" sx={{ listStyle: 'none', m: 0, p: 0 }}>
          {entries.map((entry) => (
            <Box component="li" key={entry.id}>
              <ListRow
                primary={isKnownAction(entry.action) ? t(`action.${entry.action}`) : entry.action}
                meta={entry.actor_label}
                trailing={formatDateTime(entry.created_at, locale)}
                secondary={
                  <>
                    <Box component="span" sx={{ display: 'block', fontStyle: 'italic' }}>
                      “{entry.reason}”
                    </Box>
                    {changesOf(entry).map((change) => (
                      <Box component="span" key={change.field} sx={{ display: 'block' }}>
                        {t(`fields.${change.field}`)}:{' '}
                        {entry.before ? `${show(change, change.before)} → ${show(change, change.after)}` : show(change, change.after)}
                      </Box>
                    ))}
                  </>
                }
              />
            </Box>
          ))}
        </Box>
      )}
      {next && (
        <Button onClick={() => fetchPage(next).then((data) => apply(data, true))} fullWidth size="large" sx={{ mt: 1, minHeight: 48 }}>
          {t('loadMore')}
        </Button>
      )}
    </Panel>
  );
}
