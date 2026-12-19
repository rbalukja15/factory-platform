'use client';

import { useEffect, useState } from 'react';

export type Resource<T> = { status: 'loading' | 'offline' | 'notFound' } | { status: 'ready'; data: T };

/**
 * One GET, with the three ways it can fail. `retry` loads it again. An answer
 * for older `deps` shows as loading, not as the new request's result.
 */
export function useResource<T>(load: (signal: AbortSignal) => Promise<{ data?: T; response: Response }>, deps: unknown[]) {
  const [attempt, setAttempt] = useState(0);
  const key = JSON.stringify([...deps, attempt]);
  const [loaded, setLoaded] = useState<{ key: string; state: Resource<T> } | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    const settle = (state: Resource<T>) => !controller.signal.aborted && setLoaded({ key, state });
    load(controller.signal)
      .then(({ data, response }) => {
        if (data !== undefined) settle({ status: 'ready', data });
        else settle({ status: response.status === 404 ? 'notFound' : 'offline' });
      })
      .catch(() => settle({ status: 'offline' }));
    return () => controller.abort();
    // `load` is a new function every render; what it reads is in `deps`.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  const state: Resource<T> = loaded && loaded.key === key ? loaded.state : { status: 'loading' };
  return { state, retry: () => setAttempt((n) => n + 1) };
}
