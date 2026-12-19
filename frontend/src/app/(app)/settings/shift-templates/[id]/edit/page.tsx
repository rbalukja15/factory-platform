import AdminOnly from '@/components/settings/AdminOnly';
import { EditTemplate } from '@/components/settings/TemplateRoutes';

export default async function EditShiftVersionPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <AdminOnly>
      <EditTemplate id={id} />
    </AdminOnly>
  );
}
