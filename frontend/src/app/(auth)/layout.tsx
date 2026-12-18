import type { ReactNode } from 'react';
import { Box, Stack } from '@mui/material';
import Brand from '@/components/Brand';
import LanguageSwitch from '@/components/auth/LanguageSwitch';

/** The signed-out pages: one narrow column, big touch targets, no sidebar. */
export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <Box
      component="main"
      sx={{
        minHeight: '100dvh',
        display: 'flex',
        justifyContent: 'center',
        alignItems: { xs: 'flex-start', sm: 'center' },
        px: 2,
        // Clear the notch and home bar in the installed app (viewport-fit=cover).
        pt: 'max(48px, env(safe-area-inset-top))',
        pb: 'max(24px, env(safe-area-inset-bottom))',
        bgcolor: 'background.default',
      }}
    >
      <Stack spacing={3} sx={{ width: '100%', maxWidth: 420 }}>
        <Box sx={{ display: 'flex', justifyContent: 'center' }}>
          <Brand />
        </Box>
        {children}
        <Box sx={{ display: 'flex', justifyContent: 'center' }}>
          <LanguageSwitch />
        </Box>
      </Stack>
    </Box>
  );
}
