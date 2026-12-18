import type { NextConfig } from 'next';
import createNextIntlPlugin from 'next-intl/plugin';

const withNextIntl = createNextIntlPlugin('./src/i18n/request.ts');

const nextConfig: NextConfig = {
  output: 'standalone',
  // Django's URLs end in a slash (/api/schema/). Next would strip it with a
  // redirect before src/proxy.ts forwards the request, and Django would add it
  // back, in a loop.
  skipTrailingSlashRedirect: true,
};

export default withNextIntl(nextConfig);
