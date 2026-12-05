import { createFileRoute } from '@tanstack/react-router'
import { RoleGuard } from '@/components/svr/role-guard'
import { EmployeePerformancePage } from '@/features/departments/employee-performance'

export const Route = createFileRoute('/_authenticated/employees/$id')({
  component: function EmployeePerformanceRoute() {
    const { id } = Route.useParams()
    return (
      <RoleGuard allowedRoles={['admin', 'supervisor', 'agent']}>
        <EmployeePerformancePage agentId={id} />
      </RoleGuard>
    )
  },
})
