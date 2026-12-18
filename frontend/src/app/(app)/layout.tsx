import type { ReactNode } from 'react';
import AppShell from '@/components/AppShell';
import { SessionProvider } from '@/lib/session';

/** Every page behind the login: the signed-in user, then the sidebar shell. */
export default function AppLayout({ children }: { children: ReactNode }) {
  return (
    <SessionProvider>
      <AppShell>{children}</AppShell>
    </SessionProvider>
  );
}
