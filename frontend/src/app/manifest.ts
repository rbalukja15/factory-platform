import type { MetadataRoute } from 'next';
import sq from '../../messages/sq.json';

/**
 * The install manifest, in Albanian only. Browsers fetch it without cookies,
 * so it can't follow the language chosen in the app, and the people who
 * install it work in Albanian.
 */
export default function manifest(): MetadataRoute.Manifest {
  return {
    id: '/',
    name: sq.app.name,
    short_name: sq.app.name,
    description: sq.app.description,
    lang: 'sq',
    start_url: '/',
    scope: '/',
    display: 'standalone',
    // The kit theme's light paper, and its header (surface.card).
    background_color: '#FBFAF6',
    theme_color: '#FFFFFF',
    icons: [
      { src: '/icons/icon-192.png', sizes: '192x192', type: 'image/png', purpose: 'any' },
      { src: '/icons/icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'any' },
      { src: '/icons/maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
    ],
  };
}
