'use client';

import { useTranslations } from 'next-intl';
import { EmptyState } from '@rbalukja15/ui-components';
import EmployeeForm from '@/components/employees/EmployeeForm';
import { useSession } from '@/lib/session';

export default function NewEmployeePage() {
  const t = useTranslations('employees');
  const { can } = useSession();
  return can('edit_employees') ? <EmployeeForm /> : <EmptyState title={t('errors.forbidden')} />;
}
