import AdminOnly from '@/components/settings/AdminOnly';
import { EditDetection } from '@/components/settings/DetectionRoutes';

export default async function EditDetectionPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <AdminOnly>
      <EditDetection id={id} />
    </AdminOnly>
  );
}
