import type { Metadata, Viewport } from 'next';
import type { ReactNode } from 'react';
import { Mona_Sans } from 'next/font/google';
import { AppRouterCacheProvider } from '@mui/material-nextjs/v16-appRouter';
import { NextIntlClientProvider } from 'next-intl';
import { getLocale, getTranslations } from 'next-intl/server';
import Providers from '@/components/Providers';

// The kit theme's one typeface. next/font downloads it at build time and serves
// it from our own origin: no request to Google from the factory's Wi-Fi, and
// no visitor addresses sent there. The theme reads it through this variable
// (see the theme overrides in components/Providers).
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
  // The browser bar takes the colour of the kit's header (surface.card), so it
  // reads as part of the app. It follows the system's light or dark setting;
  // the in-app toggle can't reach it.
  themeColor: [
    { media: '(prefers-color-scheme: light)', color: '#FFFFFF' },
    { media: '(prefers-color-scheme: dark)', color: '#2A2723' },
  ],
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
            <Providers>{children}</Providers>
          </NextIntlClientProvider>
        </AppRouterCacheProvider>
      </body>
    </html>
  );
}
