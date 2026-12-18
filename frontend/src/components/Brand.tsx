'use client';

import { Box, Typography } from '@mui/material';
import { useTranslations } from 'next-intl';

/** Logo and name at the top of the sidebar; the logo alone on the collapsed rail. */
export default function Brand({ collapsed = false }: { collapsed?: boolean }) {
  const t = useTranslations('app');
  return (
    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, minWidth: 0 }}>
      {/* eslint-disable-next-line @next/next/no-img-element -- a 30px SVG gains nothing from next/image */}
      <img src="/logo/mark.svg" alt="" width={30} height={30} />
      {!collapsed && (
        <Box sx={{ minWidth: 0 }}>
          <Typography sx={{ fontSize: '1.2rem', letterSpacing: '-0.02em', fontWeight: 600, lineHeight: 1.1 }}>
            {t('name')}
          </Typography>
          <Typography variant="caption" noWrap sx={(theme) => ({ color: theme.palette.nav.muted, display: 'block' })}>
            {t('tagline')}
          </Typography>
        </Box>
      )}
    </Box>
  );
}
