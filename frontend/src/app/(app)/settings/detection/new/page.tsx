import AdminOnly from '@/components/settings/AdminOnly';
import { NewDetectionVersion } from '@/components/settings/DetectionRoutes';

export default function NewDetectionPage() {
  return (
    <AdminOnly>
      <NewDetectionVersion />
    </AdminOnly>
  );
}
