import { createFileRoute } from '@tanstack/react-router'
import { RoleGuard } from '@/components/svr/role-guard'
import { DepartmentDetailPage } from '@/features/departments/department-detail'

export const Route = createFileRoute('/_authenticated/departments/$slug')({
  component: function DepartmentDetailRoute() {
    const { slug } = Route.useParams()
    return (
      <RoleGuard allowedRoles={['admin', 'supervisor']}>
        <DepartmentDetailPage slug={slug} />
      </RoleGuard>
    )
  },
})
