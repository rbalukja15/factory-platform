import type { Metadata } from 'next';
import { getTranslations } from 'next-intl/server';
import ResetPasswordForm from '@/components/auth/ResetPasswordForm';

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations('auth'))('resetTitle') };
}

export default async function ResetPasswordPage({
  searchParams,
}: {
  searchParams: Promise<{ uid?: string; token?: string }>;
}) {
  const { uid = '', token = '' } = await searchParams;
  return <ResetPasswordForm uid={uid} token={token} />;
}
