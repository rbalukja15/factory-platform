'use client';

import type { ReactNode } from 'react';
import { ThemeModeProvider, type ThemeOverrides } from '@rbalukja15/ui-components';

// Mona Sans as self-hosted by next/font in app/layout.tsx, ahead of the kit's
// own fallbacks.
const THEME_OVERRIDES: ThemeOverrides = {
  typography: {
    fontFamily: 'var(--font-mona-sans), system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif',
  },
};

const THEME_STORAGE_KEY = 'factory:theme-mode';

/**
 * The shared react-ui-kit theme, as in vetapp, so Mario's apps share one
 * design. It wraps every page, signed in or not. Override tokens through
 * ThemeModeProvider's `overrides` rather than restyling components one by one.
 */
export default function Providers({ children }: { children: ReactNode }) {
  return (
    <ThemeModeProvider defaultMode="system" storageKey={THEME_STORAGE_KEY} overrides={THEME_OVERRIDES}>
      {children}
    </ThemeModeProvider>
  );
}
