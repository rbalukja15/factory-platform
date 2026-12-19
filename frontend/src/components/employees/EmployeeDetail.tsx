'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useLocale, useTranslations } from 'next-intl';
import {
  ArrowBack as BackIcon,
  BadgeOutlined as DetailsIcon,
  CloudOffOutlined as OfflineIcon,
  Edit as EditIcon,
  PersonOffOutlined as NotFoundIcon,
} from '@mui/icons-material';
import { Button, Stack } from '@mui/material';
import { EmptyState, PageHeader, PageSkeleton, Panel, Pill, SummaryList } from '@rbalukja15/ui-components';
import EmployeeForm from '@/components/employees/EmployeeForm';
import EmployeeHistory from '@/components/employees/EmployeeHistory';
import StatusPill from '@/components/employees/StatusPill';
import { api } from '@/lib/api/client';
import { formatDate } from '@/lib/employees/dates';
import type { Employee } from '@/lib/employees/form';
import { useSession } from '@/lib/session';

type State = { status: 'loading' | 'offline' | 'notFound' } | { status: 'ready'; employee: Employee };

/** One employee: details and history, or (`edit`) the form to change them. */
export default function EmployeeDetail({ id, edit = false }: { id: string; edit?: boolean }) {
  const t = useTranslations('employees');
  const locale = useLocale();
  const { can } = useSession();
  const [state, setState] = useState<State>({ status: 'loading' });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    api
      .GET('/api/v1/employees/{id}/', { params: { path: { id } } })
      .then(({ data, response }) => {
        if (cancelled) return;
        if (data) setState({ status: 'ready', employee: data });
        else setState({ status: response.status === 404 ? 'notFound' : 'offline' });
      })
      .catch(() => !cancelled && setState({ status: 'offline' }));
    return () => {
      cancelled = true;
    };
  }, [id, attempt]);

  const back = (
    <Button component={Link} href="/employees" startIcon={<BackIcon />} sx={{ alignSelf: 'flex-start' }}>
      {t('back')}
    </Button>
  );

  if (state.status === 'loading') return <PageSkeleton label={t('loading')} />;
  if (state.status !== 'ready') {
    return (
      <Stack spacing={2}>
        {back}
        {state.status === 'notFound' ? (
          <EmptyState icon={<NotFoundIcon />} title={t('notFound')} />
        ) : (
          <EmptyState icon={<OfflineIcon />} title={t('errors.offline')} actionLabel={t('retry')} onAction={() => setAttempt((n) => n + 1)} />
        )}
      </Stack>
    );
  }

  const { employee } = state;
  const canEdit = can('edit_employees');
  if (edit) {
    return canEdit ? <EmployeeForm employee={employee} /> : <EmptyState title={t('errors.forbidden')} />;
  }

  return (
    <Stack spacing={2.5}>
      {back}
      <PageHeader
        title={employee.full_name}
        subtitle={t('number', { number: employee.external_no })}
        actions={
          canEdit && (
            <Button
              component={Link}
              href={`/employees/${employee.id}/edit`}
              variant="contained"
              size="large"
              startIcon={<EditIcon />}
              sx={{ minHeight: 48 }}
            >
              {t('edit')}
            </Button>
          )
        }
      />
      <Panel
        title={t('details')}
        icon={<DetailsIcon fontSize="inherit" />}
        action={employee.needs_review ? <Pill tone="info">{t('needsReview')}</Pill> : undefined}
      >
        <SummaryList
          items={[
            { label: t('fields.status'), value: <StatusPill status={employee.status ?? 'active'} /> },
            { label: t('fields.department'), value: employee.department || '—' },
            { label: t('fields.hire_date'), value: formatDate(employee.hire_date, locale) || '—' },
            { label: t('fields.leave_date'), value: formatDate(employee.leave_date, locale) || '—' },
            { label: t('fields.is_shift_worker'), value: employee.is_shift_worker ? t('yes') : t('no') },
          ]}
        />
      </Panel>
      {/* The history is for those who may edit: the server refuses it to everyone else. */}
      {canEdit && <EmployeeHistory employeeId={employee.id} version={employee.updated_at} />}
    </Stack>
  );
}
