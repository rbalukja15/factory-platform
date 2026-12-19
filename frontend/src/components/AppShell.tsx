'use client';

import type { ReactNode } from 'react';
import { useState, useTransition } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';
import {
  DarkMode as DarkModeIcon,
  GroupsOutlined as EmployeesIcon,
  LightMode as LightModeIcon,
  Logout as LogoutIcon,
  SettingsOutlined as SettingsIcon,
  Today as TodayIcon,
  Translate as LanguageIcon,
} from '@mui/icons-material';
import { Snackbar } from '@mui/material';
import { AppShell as KitAppShell, useThemeMode, type NavItem } from '@rbalukja15/ui-components';
import Brand from '@/components/Brand';
import type { Locale } from '@/i18n/config';
import { useSession, type Capability } from '@/lib/session';

const DRAWER_COLLAPSED_KEY = 'factory:drawer-collapsed:v1';

/** Language names are written in their own language, whatever the UI's. */
const LANGUAGE_NAMES: Record<Locale, string> = { sq: 'Shqip', en: 'English' };

/** Sidebar destinations, in order, each with the capability it needs (none: everyone). */
const DESTINATIONS: { href: string; labelKey: 'today' | 'employees' | 'settings'; icon: ReactNode; needs?: Capability }[] = [
  { href: '/', labelKey: 'today', icon: <TodayIcon /> },
  { href: '/employees', labelKey: 'employees', icon: <EmployeesIcon />, needs: 'view_employees' },
  { href: '/settings', labelKey: 'settings', icon: <SettingsIcon />, needs: 'manage_system' },
];

/**
 * The kit's sidebar shell, as in vetapp. Shows only the destinations the
 * user's role may open; Django still checks every request.
 */
export default function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const locale = useLocale();
  const t = useTranslations('nav');
  const tAuth = useTranslations('auth');
  const [logoutFailed, setLogoutFailed] = useState(false);
  const { mode, toggle: toggleMode } = useThemeMode();
  const { user, can, setLanguage, logout } = useSession();
  const [, startTransition] = useTransition();

  const allowed = DESTINATIONS.filter((d) => !d.needs || can(d.needs));
  const navItems: NavItem[] = allowed.map((d) => ({ href: d.href, label: t(d.labelKey), icon: d.icon }));
  // A page under a destination (/employees/…) keeps its title.
  const current = allowed.find((d) => d.href === pathname || (d.href !== '/' && pathname.startsWith(`${d.href}/`)));

  const otherLocale: Locale = locale === 'sq' ? 'en' : 'sq';
  const name = [user.first_name, user.last_name].filter(Boolean).join(' ') || user.email;

  const footerItems: NavItem[] = [
    // Named for the language it switches to, so it reads right in either.
    {
      key: 'language',
      label: LANGUAGE_NAMES[otherLocale],
      icon: <LanguageIcon />,
      onClick: () => startTransition(() => setLanguage(otherLocale)),
    },
    {
      key: 'theme',
      label: mode === 'light' ? t('darkMode') : t('lightMode'),
      icon: mode === 'light' ? <DarkModeIcon /> : <LightModeIcon />,
      onClick: toggleMode,
    },
    {
      key: 'logout',
      // Who is signed in, on the button that ends it: shift leaders share phones.
      label: `${t('logout')} (${name})`,
      icon: <LogoutIcon />,
      onClick: () =>
        startTransition(async () => {
          setLogoutFailed(!(await logout()));
        }),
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
      <Snackbar
        open={logoutFailed}
        onClose={() => setLogoutFailed(false)}
        autoHideDuration={8000}
        message={`${tAuth('logoutFailed')} ${tAuth('offline')}`}
      />
    </KitAppShell>
  );
}
