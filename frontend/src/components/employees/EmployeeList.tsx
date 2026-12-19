'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useTranslations } from 'next-intl';
import { Add as AddIcon, CloudOffOutlined as OfflineIcon, GroupsOutlined as PeopleIcon } from '@mui/icons-material';
import { Box, Button, Stack, Typography } from '@mui/material';
import {
  EmptyState,
  FilterChips,
  FloatingCreateButton,
  ListRow,
  PageHeader,
  Panel,
  Pill,
  SearchField,
  TableSkeleton,
  useUrlSearch,
  useUrlState,
} from '@rbalukja15/ui-components';
import StatusPill from '@/components/employees/StatusPill';
import { api } from '@/lib/api/client';
import { STATUSES, type Employee, type EmployeeStatus } from '@/lib/employees/form';
import { useSession } from '@/lib/session';

type StatusFilter = EmployeeStatus | 'all';
const DEFAULTS = { q: '', status: 'active' as StatusFilter };

type Loaded =
  | { status: 'offline' }
  | { status: 'ready'; employees: Employee[]; count: number; next: string | null; loadingMore: boolean; loadMoreFailed?: boolean };
/** What was loaded, and for which search: a result for an older search shows as loading. */
type State = Loaded & { key: string };

/** Everyone in the factory, searchable, active people first. Phone first: one row per person. */
export default function EmployeeList() {
  const t = useTranslations('employees');
  const { can } = useSession();
  const [filters, setFilters] = useUrlState(DEFAULTS);
  const [search, setSearch, query] = useUrlSearch(filters.q, (q) => setFilters({ q }));
  const [attempt, setAttempt] = useState(0);
  const key = JSON.stringify([query, filters.status, attempt]);
  const [loaded, setState] = useState<State | null>(null);
  const state = loaded && loaded.key === key ? loaded : ({ status: 'loading' } as const);

  useEffect(() => {
    const controller = new AbortController();
    api
      .GET('/api/v1/employees/', {
        params: {
          query: {
            search: query || undefined,
            status: filters.status === 'all' ? undefined : filters.status,
          },
        },
        signal: controller.signal,
      })
      .then(({ data }) => {
        if (data)
          setState({ key, status: 'ready', employees: data.results, count: data.count, next: data.next ?? null, loadingMore: false });
        else setState({ key, status: 'offline' });
      })
      .catch(() => {
        if (!controller.signal.aborted) setState({ key, status: 'offline' });
      });
    return () => controller.abort();
    // `key` covers query, status and attempt.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  async function loadMore() {
    if (state.status !== 'ready' || !state.next) return;
    setState({ ...state, key, loadingMore: true, loadMoreFailed: false });
    // `next` is the server's absolute URL for the following page; keep only its query.
    const page = new URL(state.next).searchParams.get('page') ?? undefined;
    const { data } = await api
      .GET('/api/v1/employees/', {
        params: {
          query: {
            search: query || undefined,
            status: filters.status === 'all' ? undefined : filters.status,
            page: page ? Number(page) : undefined,
          },
        },
      })
      .catch(() => ({ data: undefined }));
    setState((current) =>
      // A late answer for an older search or filter must not join the new results.
      current?.status !== 'ready' || current.key !== key
        ? current
        : data
          ? {
              ...current,
              employees: [
                ...current.employees,
                // Pages can overlap when someone is added meanwhile: show each person once.
                ...data.results.filter((r) => !current.employees.some((e) => e.id === r.id)),
              ],
              next: data.next ?? null,
              loadingMore: false,
              loadMoreFailed: false,
            }
          : { ...current, loadingMore: false, loadMoreFailed: true },
    );
  }

  const canEdit = can('edit_employees');
  const filtered = Boolean(query) || filters.status !== 'active';

  return (
    <Stack spacing={2.5}>
      <PageHeader
        title={t('title')}
        subtitle={state.status === 'ready' ? t('subtitle', { count: state.count }) : undefined}
        actions={
          canEdit && (
            <Button
              component={Link}
              href="/employees/new"
              variant="contained"
              startIcon={<AddIcon />}
              sx={{ display: { xs: 'none', md: 'inline-flex' } }}
            >
              {t('add')}
            </Button>
          )
        }
      />
      <Stack spacing={1.5}>
        <SearchField
          label={t('search')}
          placeholder={t('searchPlaceholder')}
          value={search}
          onChange={setSearch}
          size="medium"
          fullWidth
        />
        <FilterChips
          aria-label={t('statusFilter')}
          options={[...STATUSES.map((value) => ({ value, label: t(`status.${value}`) })), { value: 'all' as const, label: t('all') }]}
          value={filters.status}
          onChange={(status) => setFilters({ status })}
        />
      </Stack>

      {state.status === 'loading' && <TableSkeleton rows={6} columns={1} showHeader={false} label={t('loading')} />}
      {state.status === 'offline' && (
        <EmptyState
          icon={<OfflineIcon />}
          title={t('errors.offline')}
          actionLabel={t('retry')}
          onAction={() => setAttempt((n) => n + 1)}
        />
      )}
      {state.status === 'ready' && state.employees.length === 0 && (
        <EmptyState
          icon={<PeopleIcon />}
          title={filtered ? t('noMatchesTitle') : t('emptyTitle')}
          description={filtered ? t('noMatchesDescription') : t('emptyDescription')}
          {...(!filtered && canEdit ? { actionLabel: t('add'), href: '/employees/new', LinkComponent: Link } : {})}
        />
      )}
      {state.status === 'ready' && state.employees.length > 0 && (
        <Panel aria-label={t('title')}>
          <Box component="ul" sx={{ listStyle: 'none', m: 0, p: 0 }}>
            {state.employees.map((employee) => (
              <Box component="li" key={employee.id}>
                <ListRow
                  href={`/employees/${employee.id}`}
                  LinkComponent={Link}
                  primary={employee.full_name}
                  meta={t('number', { number: employee.external_no })}
                  secondary={employee.department || t('noDepartment')}
                  trailing={
                    employee.needs_review ? (
                      <Pill tone="info">{t('needsReview')}</Pill>
                    ) : employee.status && employee.status !== 'active' ? (
                      <StatusPill status={employee.status} />
                    ) : undefined
                  }
                />
              </Box>
            ))}
          </Box>
          {state.loadMoreFailed && (
            <Typography role="alert" color="error" sx={{ mt: 1, textAlign: 'center' }}>
              {t('errors.offline')}
            </Typography>
          )}
          {state.next && (
            <Button onClick={loadMore} disabled={state.loadingMore} fullWidth size="large" sx={{ mt: 1, minHeight: 48 }}>
              {t('loadMore')}
            </Button>
          )}
        </Panel>
      )}
      {canEdit && (
        <FloatingCreateButton label={t('add')} icon={<AddIcon />} href="/employees/new" LinkComponent={Link} />
      )}
    </Stack>
  );
}
