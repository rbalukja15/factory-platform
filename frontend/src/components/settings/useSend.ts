'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { loginUrl } from '@/lib/auth';
import { settle, type Problem } from '@/lib/settings/submit';

/**
 * Sends a settings form and keeps what the screen shows about it: busy, the
 * problem banner and the server's per-field messages. A success leaves `busy`
 * on, because `onOk` leaves the page.
 */
export function useSend() {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [server, setServer] = useState<Record<string, string>>({});

  async function send<T>(request: () => Promise<{ data?: T; error?: unknown; response: Response }>, onOk: (data: T) => void) {
    setBusy(true);
    setProblem(null);
    const outcome = await settle(request());
    if (outcome.kind === 'ok') return onOk(outcome.data);
    setBusy(false);
    if (outcome.kind === 'login') return router.replace(loginUrl(window.location.pathname));
    setServer(outcome.fields);
    setProblem(outcome.problem);
  }

  return {
    send,
    busy,
    problem,
    setProblem,
    server,
    clearServer: (key: string) => setServer((current) => ({ ...current, [key]: '' })),
  };
}
