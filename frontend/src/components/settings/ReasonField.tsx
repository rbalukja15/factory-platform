'use client';

import { useTranslations } from 'next-intl';
import { TextField } from '@mui/material';

/** Why a record changes, for the history: required to correct or delete, optional to add. */
export default function ReasonField({
  value,
  onChange,
  required,
  error,
}: {
  value: string;
  onChange: (value: string) => void;
  required: boolean;
  error?: string;
}) {
  const t = useTranslations('settings');
  return (
    <TextField
      name="reason"
      label={required ? t('reason') : t('reasonOptional')}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      slotProps={{ htmlInput: { maxLength: 1000 } }}
      error={Boolean(error)}
      helperText={error ?? t('reasonHelp')}
      required={required}
      multiline
      minRows={2}
      fullWidth
    />
  );
}
