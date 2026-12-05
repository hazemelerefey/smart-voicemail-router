import { createFileRoute } from '@tanstack/react-router'
import { FollowUpQueuePage } from '@/features/reports/follow-up-page'

export const Route = createFileRoute('/_authenticated/follow-up')({
  component: FollowUpQueuePage,
})
