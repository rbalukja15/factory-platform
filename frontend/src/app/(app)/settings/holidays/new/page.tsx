import AdminOnly from '@/components/settings/AdminOnly';
import HolidayForm from '@/components/settings/HolidayForm';

const parseYear = (value: string | string[] | undefined) => (typeof value === 'string' && /^\d{4}$/.test(value) ? Number(value) : undefined);

export default async function NewHolidayPage({ searchParams }: { searchParams: Promise<{ year?: string | string[] }> }) {
  const { year } = await searchParams;
  return (
    <AdminOnly>
      <HolidayForm year={parseYear(year)} />
    </AdminOnly>
  );
}
