import type { Metadata, Viewport } from 'next';
import type { ReactNode } from 'react';
import { Mona_Sans } from 'next/font/google';
import { AppRouterCacheProvider } from '@mui/material-nextjs/v16-appRouter';
import { NextIntlClientProvider } from 'next-intl';
import { getLocale, getTranslations } from 'next-intl/server';
import AppShell from '@/components/AppShell';
import ServiceWorker from '@/components/ServiceWorker';

// The kit theme's one typeface. next/font downloads it at build time and serves
// it from our own origin: no request to Google from the factory's Wi-Fi, and
// no visitor addresses sent there. The theme reads it through this variable
// (see AppShell's theme overrides).
const monaSans = Mona_Sans({ subsets: ['latin', 'latin-ext'], variable: '--font-mona-sans', display: 'swap' });

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations('app');
  return {
    title: { default: t('name'), template: `%s · ${t('name')}` },
    description: t('description'),
    applicationName: t('name'),
    appleWebApp: { capable: true, title: t('name'), statusBarStyle: 'default' },
    icons: { apple: '/icons/apple-touch-icon.png' },
  };
}

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  viewportFit: 'cover',
  themeColor: '#0F766E',
};

export default async function RootLayout({ children }: { children: ReactNode }) {
  const locale = await getLocale();

  return (
    <html lang={locale} className={monaSans.variable}>
      <body>
        {/* Puts Emotion's server-rendered styles in <head>, so hydration
            doesn't meet stray <style> tags in <body>. */}
        <AppRouterCacheProvider>
          <NextIntlClientProvider>
            <AppShell>{children}</AppShell>
          </NextIntlClientProvider>
        </AppRouterCacheProvider>
        <ServiceWorker />
      </body>
    </html>
  );
}
