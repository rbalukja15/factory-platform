// Service worker: registered so the app installs as a PWA. It caches nothing
// yet; offline support for shift leaders on weak factory Wi-Fi comes with the
// screens that need it.
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (event) => event.waitUntil(self.clients.claim()));
