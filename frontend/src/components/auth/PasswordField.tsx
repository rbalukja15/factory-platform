'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';
import { IconButton, InputAdornment, TextField, type TextFieldProps } from '@mui/material';
import { Visibility as ShowIcon, VisibilityOff as HideIcon } from '@mui/icons-material';

/** A password box with a show/hide eye: typing on a phone keyboard goes wrong often. */
export default function PasswordField(props: TextFieldProps) {
  const t = useTranslations('auth');
  const [visible, setVisible] = useState(false);
  return (
    <TextField
      {...props}
      type={visible ? 'text' : 'password'}
      slotProps={{
        ...props.slotProps,
        input: {
          endAdornment: (
            <InputAdornment position="end">
              <IconButton
                onClick={() => setVisible((v) => !v)}
                aria-label={visible ? t('hidePassword') : t('showPassword')}
                edge="end"
              >
                {visible ? <HideIcon /> : <ShowIcon />}
              </IconButton>
            </InputAdornment>
          ),
        },
      }}
    />
  );
}
