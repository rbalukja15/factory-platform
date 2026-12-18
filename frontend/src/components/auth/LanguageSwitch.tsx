'use client';

import { useTransition } from 'react';
import { useRouter } from 'next/navigation';
import { useLocale } from 'next-intl';
import { Button } from '@mui/material';
import { Translate as LanguageIcon } from '@mui/icons-material';
import { setLocale } from '@/i18n/actions';
import type { Locale } from '@/i18n/config';

const LANGUAGE_NAMES: Record<Locale, string> = { sq: 'Shqip', en: 'English' };

/** Before sign-in the language lives only in the cookie; afterwards it follows the account. */
export default function LanguageSwitch() {
  const locale = useLocale();
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const other: Locale = locale === 'sq' ? 'en' : 'sq';
  return (
    <Button
      color="inherit"
      startIcon={<LanguageIcon />}
      disabled={pending}
      onClick={() =>
        startTransition(async () => {
          await setLocale(other);
          router.refresh();
        })
      }
      lang={other}
    >
      {LANGUAGE_NAMES[other]}
    </Button>
  );
}
