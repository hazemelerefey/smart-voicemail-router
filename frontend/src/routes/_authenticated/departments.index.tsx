import { createFileRoute } from '@tanstack/react-router'
import { RoleGuard } from '@/components/svr/role-guard'
import { DepartmentsOverviewPage } from '@/features/departments/departments-overview'

export const Route = createFileRoute('/_authenticated/departments/')({
  component: () => (
    <RoleGuard allowedRoles={['admin', 'supervisor']}>
      <DepartmentsOverviewPage />
    </RoleGuard>
  ),
})
