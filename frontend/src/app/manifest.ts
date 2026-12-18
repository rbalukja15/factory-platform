import type { MetadataRoute } from 'next';
import { getTranslations } from 'next-intl/server';

/**
 * The install manifest. Its text follows the visitor's language, read from the
 * same cookie as the pages, so the home-screen name matches the app.
 */
export default async function manifest(): Promise<MetadataRoute.Manifest> {
  const t = await getTranslations('app');
  return {
    id: '/',
    name: t('name'),
    short_name: t('name'),
    description: t('description'),
    start_url: '/',
    scope: '/',
    display: 'standalone',
    orientation: 'portrait',
    // The kit theme's light paper and teal brand colour.
    background_color: '#FBFAF6',
    theme_color: '#0F766E',
    icons: [
      { src: '/icons/icon-192.png', sizes: '192x192', type: 'image/png', purpose: 'any' },
      { src: '/icons/icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'any' },
      { src: '/icons/maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
    ],
  };
}
