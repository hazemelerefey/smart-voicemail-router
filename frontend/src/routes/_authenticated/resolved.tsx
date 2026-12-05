import { createFileRoute } from '@tanstack/react-router'
import { ResolvedCasesPage } from '@/features/reports/resolved-page'

export const Route = createFileRoute('/_authenticated/resolved')({
  component: ResolvedCasesPage,
})
