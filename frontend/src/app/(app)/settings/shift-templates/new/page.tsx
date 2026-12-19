import AdminOnly from '@/components/settings/AdminOnly';
import ShiftTemplateForm from '@/components/settings/ShiftTemplateForm';

export default function NewShiftPage() {
  return (
    <AdminOnly>
      <ShiftTemplateForm mode={{ kind: 'newShift' }} />
    </AdminOnly>
  );
}
