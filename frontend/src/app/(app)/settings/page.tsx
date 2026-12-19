import AdminOnly from '@/components/settings/AdminOnly';
import SettingsHub from '@/components/settings/SettingsHub';

export default function SettingsPage() {
  return (
    <AdminOnly>
      <SettingsHub />
    </AdminOnly>
  );
}
