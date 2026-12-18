import type { Metadata, Viewport } from 'next';
import type { ReactNode } from 'react';
import { AppRouterCacheProvider } from '@mui/material-nextjs/v16-appRouter';
import { NextIntlClientProvider } from 'next-intl';
import { getLocale, getTranslations } from 'next-intl/server';
import AppShell from '@/components/AppShell';
import ServiceWorker from '@/components/ServiceWorker';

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
    <html lang={locale}>
      <head>
        {/* Mona Sans is the kit theme's one typeface, loaded the same way as in
            vetapp. The rule's warning is about the Pages Router; this is the
            App Router root layout, shared by every page. */}
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        {/* eslint-disable-next-line @next/next/no-page-custom-font */}
        <link
          href="https://fonts.googleapis.com/css2?family=Mona+Sans:wght@400..700&display=swap"
          rel="stylesheet"
        />
      </head>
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
