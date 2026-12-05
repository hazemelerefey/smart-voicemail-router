import { createFileRoute } from '@tanstack/react-router'
import { TicketDetailPage } from '@/features/tickets/ticket-detail'

type TicketDetailSearch = { autostart?: string }

export const Route = createFileRoute('/_authenticated/tickets/$id')({
  validateSearch: (search: Record<string, unknown>): TicketDetailSearch =>
    typeof search.autostart === 'string' ? { autostart: search.autostart } : {},
  component: function TicketDetailRoute() {
    const { id } = Route.useParams()
    const { autostart } = Route.useSearch()
    return <TicketDetailPage ticketId={id} autoStart={autostart === '1'} />
  },
})
