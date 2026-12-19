'use client';

import Loading from '@/components/settings/Loading';
import DetectionForm from '@/components/settings/DetectionForm';
import { useResource, type Resource } from '@/components/settings/useResource';
import { api } from '@/lib/api/client';
import { useSession } from '@/lib/session';
import type { DetectionSettings } from '@/lib/settings/forms';
import { todayIn, versionState } from '@/lib/settings/versions';

/** A new version, starting from the one in force (or the newest, or the defaults). */
export function NewDetectionVersion() {
  const { user } = useSession();
  const today = todayIn(user.company?.timezone ?? 'Europe/Tirane');
  const { state, retry } = useResource((signal) => api.GET('/api/v1/settings/detection/', { signal }), []);
  const base: Resource<DetectionSettings | undefined> =
    state.status === 'ready'
      ? {
          status: 'ready',
          data:
            state.data.find((v) => versionState(v, today) === 'current') ??
            [...state.data].sort((a, b) => b.effective_from.localeCompare(a.effective_from))[0],
        }
      : state;
  return <Loading state={base} retry={retry}>{(from) => <DetectionForm mode={{ kind: 'newVersion', base: from }} />}</Loading>;
}

/** Fix a version that has not started yet. */
export function EditDetection({ id }: { id: string }) {
  const { state, retry } = useResource((signal) => api.GET('/api/v1/settings/detection/{id}/', { params: { path: { id } }, signal }), [id]);
  return <Loading state={state} retry={retry}>{(version) => <DetectionForm mode={{ kind: 'correct', version }} />}</Loading>;
}
