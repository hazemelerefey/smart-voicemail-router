import { createFileRoute } from '@tanstack/react-router'
import { RoleGuard } from '@/components/svr/role-guard'
import { SystemPerformancePage } from '@/features/system-performance'

export const Route = createFileRoute('/_authenticated/system-performance')({
  component: () => (
    <RoleGuard allowedRoles={['admin']}>
      <SystemPerformancePage />
    </RoleGuard>
  ),
})
