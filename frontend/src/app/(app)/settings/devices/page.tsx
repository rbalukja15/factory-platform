import AdminOnly from '@/components/settings/AdminOnly';
import DeviceHealth from '@/components/settings/DeviceHealth';

export default function DevicesPage() {
  return (
    <AdminOnly>
      <DeviceHealth />
    </AdminOnly>
  );
}
