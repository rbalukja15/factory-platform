'use client';

import { useEffect } from 'react';

/** Registers /sw.js in production builds; `next dev` runs without one. */
export default function ServiceWorker() {
  useEffect(() => {
    if (process.env.NODE_ENV !== 'production' || !('serviceWorker' in navigator)) return;
    navigator.serviceWorker.register('/sw.js', { scope: '/' }).catch(() => {
      // Not fatal: the app works without it, it just can't be installed.
    });
  }, []);
  return null;
}
