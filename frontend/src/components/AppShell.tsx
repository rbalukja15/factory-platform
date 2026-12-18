'use client';

import type { ReactNode } from 'react';
import { useTransition } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';
import {
  DarkMode as DarkModeIcon,
  LightMode as LightModeIcon,
  Today as TodayIcon,
  Translate as LanguageIcon,
} from '@mui/icons-material';
import {
  AppShell as KitAppShell,
  ThemeModeProvider,
  useThemeMode,
  type NavItem,
  type ThemeOverrides,
} from '@rbalukja15/ui-components';
import Brand from '@/components/Brand';
import { setLocale } from '@/i18n/actions';
import type { Locale } from '@/i18n/config';

// Mona Sans as self-hosted by next/font in app/layout.tsx, ahead of the kit's
// own fallbacks.
const THEME_OVERRIDES: ThemeOverrides = {
  typography: {
    fontFamily: 'var(--font-mona-sans), system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif',
  },
};

const THEME_STORAGE_KEY = 'factory:theme-mode';
const DRAWER_COLLAPSED_KEY = 'factory:drawer-collapsed:v1';

/** Language names are written in their own language, whatever the UI's. */
const LANGUAGE_NAMES: Record<Locale, string> = { sq: 'Shqip', en: 'English' };

/** Sidebar destinations, in order. */
const DESTINATIONS = [{ href: '/', labelKey: 'today', icon: <TodayIcon /> }] as const;

function Layout({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const locale = useLocale();
  const t = useTranslations('nav');
  const { mode, toggle: toggleMode } = useThemeMode();
  const [, startTransition] = useTransition();

  const navItems: NavItem[] = DESTINATIONS.map((d) => ({ href: d.href, label: t(d.labelKey), icon: d.icon }));
  const current = DESTINATIONS.find((d) => d.href === pathname);

  const otherLocale: Locale = locale === 'sq' ? 'en' : 'sq';
  const switchLanguage = () =>
    startTransition(async () => {
      await setLocale(otherLocale);
      router.refresh();
    });

  const footerItems: NavItem[] = [
    // Named for the language it switches to, so it reads right in either.
    { key: 'language', label: LANGUAGE_NAMES[otherLocale], icon: <LanguageIcon />, onClick: switchLanguage },
    {
      key: 'theme',
      label: mode === 'light' ? t('darkMode') : t('lightMode'),
      icon: mode === 'light' ? <DarkModeIcon /> : <LightModeIcon />,
      onClick: toggleMode,
    },
  ];

  return (
    <KitAppShell
      navItems={navItems}
      footerItems={footerItems}
      currentPath={pathname}
      LinkComponent={Link}
      brand={<Brand />}
      collapsedBrand={<Brand collapsed />}
      title={current ? t(current.labelKey) : undefined}
      storageKey={DRAWER_COLLAPSED_KEY}
      labels={{
        navigation: t('mainNavigation'),
        openNavigation: t('openNavigation'),
        collapseSidebar: t('collapseSidebar'),
        expandSidebar: t('expandSidebar'),
      }}
    >
      {children}
    </KitAppShell>
  );
}

/**
 * The shared react-ui-kit theme and shell, as in vetapp, so Mario's apps share
 * one design. Override tokens through ThemeModeProvider's `overrides` rather
 * than restyling components one by one.
 */
export default function AppShell({ children }: { children: ReactNode }) {
  return (
    <ThemeModeProvider defaultMode="system" storageKey={THEME_STORAGE_KEY} overrides={THEME_OVERRIDES}>
      <Layout>{children}</Layout>
    </ThemeModeProvider>
  );
}
