import EmployeeDetail from '@/components/employees/EmployeeDetail';

export default async function EditEmployeePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <EmployeeDetail id={id} edit />;
}
