'use client';

import HolidayForm from '@/components/settings/HolidayForm';
import Loading from '@/components/settings/Loading';
import { useResource } from '@/components/settings/useResource';
import { api } from '@/lib/api/client';

export default function EditHoliday({ id, year }: { id: string; year?: number }) {
  const { state, retry } = useResource((signal) => api.GET('/api/v1/holidays/{id}/', { params: { path: { id } }, signal }), [id]);
  return <Loading state={state} retry={retry}>{(holiday) => <HolidayForm holiday={holiday} year={year} />}</Loading>;
}
