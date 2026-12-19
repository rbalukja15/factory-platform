import AdminOnly from '@/components/settings/AdminOnly';
import EditHoliday from '@/components/settings/EditHoliday';

const parseYear = (value: string | string[] | undefined) => (typeof value === 'string' && /^\d{4}$/.test(value) ? Number(value) : undefined);

export default async function EditHolidayPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ year?: string | string[] }>;
}) {
  const [{ id }, { year }] = await Promise.all([params, searchParams]);
  return (
    <AdminOnly>
      <EditHoliday id={id} year={parseYear(year)} />
    </AdminOnly>
  );
}
