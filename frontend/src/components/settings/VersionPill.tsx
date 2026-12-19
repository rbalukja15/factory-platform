'use client';

import { useTranslations } from 'next-intl';
import { Pill, type PillTone } from '@rbalukja15/ui-components';
import type { VersionState } from '@/lib/settings/versions';

const TONES: Record<VersionState, PillTone> = { current: 'success', planned: 'info', past: 'neutral' };

export default function VersionPill({ state }: { state: VersionState }) {
  const t = useTranslations('settings.state');
  return <Pill tone={TONES[state]}>{t(state)}</Pill>;
}
