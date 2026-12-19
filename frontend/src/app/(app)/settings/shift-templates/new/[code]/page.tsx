import AdminOnly from '@/components/settings/AdminOnly';
import { NewTemplateVersion } from '@/components/settings/TemplateRoutes';

export default async function NewShiftVersionPage({ params }: { params: Promise<{ code: string }> }) {
  const { code } = await params;
  return (
    <AdminOnly>
      <NewTemplateVersion code={decodeURIComponent(code)} />
    </AdminOnly>
  );
}
