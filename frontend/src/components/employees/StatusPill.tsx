'use client';

import { useTranslations } from 'next-intl';
import { Pill, type PillTone } from '@rbalukja15/ui-components';
import type { EmployeeStatus } from '@/lib/employees/form';

const TONES: Record<EmployeeStatus, PillTone> = { active: 'success', inactive: 'warning', left: 'neutral' };

export default function StatusPill({ status, size }: { status: EmployeeStatus; size?: 'small' | 'medium' }) {
  const t = useTranslations('employees.status');
  return (
    <Pill tone={TONES[status]} size={size}>
      {t(status)}
    </Pill>
  );
}
