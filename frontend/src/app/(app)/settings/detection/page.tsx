import AdminOnly from '@/components/settings/AdminOnly';
import DetectionList from '@/components/settings/DetectionList';

export default function DetectionPage() {
  return (
    <AdminOnly>
      <DetectionList />
    </AdminOnly>
  );
}
