import AdminOnly from '@/components/settings/AdminOnly';
import ShiftTemplateList from '@/components/settings/ShiftTemplateList';

export default function ShiftTemplatesPage() {
  return (
    <AdminOnly>
      <ShiftTemplateList />
    </AdminOnly>
  );
}
