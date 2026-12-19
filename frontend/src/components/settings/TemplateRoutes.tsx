'use client';

import Loading from '@/components/settings/Loading';
import ShiftTemplateForm from '@/components/settings/ShiftTemplateForm';
import { useResource } from '@/components/settings/useResource';
import { api } from '@/lib/api/client';

/** A new version of a shift, starting from its newest version. */
export function NewTemplateVersion({ code }: { code: string }) {
  const { state, retry } = useResource((signal) => api.GET('/api/v1/settings/shift-templates/', { signal }), []);
  return (
    <Loading
      state={
        state.status === 'ready'
          ? (() => {
              const mine = state.data.filter((v) => v.code === code).sort((a, b) => b.effective_from.localeCompare(a.effective_from));
              return mine.length ? { status: 'ready' as const, data: mine[0] } : { status: 'notFound' as const };
            })()
          : state
      }
      retry={retry}
    >
      {(base) => <ShiftTemplateForm mode={{ kind: 'newVersion', base }} />}
    </Loading>
  );
}

/** Fix a version that has not started yet. */
export function EditTemplate({ id }: { id: string }) {
  const { state, retry } = useResource((signal) => api.GET('/api/v1/settings/shift-templates/{id}/', { params: { path: { id } }, signal }), [id]);
  return <Loading state={state} retry={retry}>{(version) => <ShiftTemplateForm mode={{ kind: 'correct', version }} />}</Loading>;
}
