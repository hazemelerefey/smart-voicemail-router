import { Link } from '@tanstack/react-router'
import { AlertTriangle, Clock, PhoneCall, User } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { SlaCountdownBadge } from '@/components/svr/sla-badge'
import { BucketText, PriorityScoreAvatar, SVR_TAG_BASE, TicketStatusText } from '@/components/svr/status-badges'
import {
  type Locale,
  formatTicketSummary,
  labelForCategory,
  labelForReviewReason,
  labelForState,
} from '@/lib/i18n'
import { formatDuration, formatUtcTimestamp } from '@/lib/taxonomy'
import type { TicketSummary, UserRole } from '@/lib/types'

interface TicketSquareCardProps {
  ticket: TicketSummary
  locale: Locale
  role: UserRole
}

export function TicketSquareCard({ ticket, locale, role }: TicketSquareCardProps) {
  const isAr = locale === 'ar'
  const L = (en: string, ar: string) => (isAr ? ar : en)
  const isSpecialist = role === 'agent'
  const canStartCall =
    isSpecialist && (ticket.status === 'ready' || ticket.status === 'follow_up' || ticket.status === 'in_progress')

  return (
    <article className='flex min-h-[264px] flex-col justify-between gap-4 rounded-xl border border-border bg-card p-5 transition-colors hover:border-foreground/25 motion-reduce:transition-none'>
      {/* Header Zone: Priority Avatar, Case Title & Live Timer */}
      <div className='space-y-3'>
        <div className='flex items-start justify-between gap-3'>
          <div className='flex min-w-0 items-start gap-3'>
            <PriorityScoreAvatar
              score={ticket.priority_score}
              bucket={ticket.queue_priority}
              size='md'
            />
            <div className='min-w-0'>
              <Link
                to='/tickets/$id'
                params={{ id: ticket.id }}
                className='block truncate text-base font-medium leading-snug text-foreground hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2'
              >
                {labelForCategory(ticket.complaint_category, locale)}
              </Link>
              <div className='mt-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground tabular-nums'>
                <span className='font-mono'>#{ticket.id.slice(0, 4).toUpperCase()}</span>
                <span>·</span>
                <span>{formatDuration(ticket.duration_seconds)}</span>
                <span>·</span>
                <span>{formatUtcTimestamp(ticket.created_at, locale)}</span>
              </div>
            </div>
          </div>

          <SlaCountdownBadge
            createdAt={ticket.created_at}
            priority={ticket.queue_priority}
            status={ticket.status}
            slaDueAt={ticket.sla_due_at}
            slaTargetMinutes={ticket.sla_target_minutes}
            slaState={ticket.sla_state}
            firstCallbackAt={ticket.first_callback_at}
            responseTimeSeconds={ticket.response_time_seconds}
            slaDelaySeconds={ticket.sla_delay_seconds}
            slaRemainingSeconds={ticket.sla_remaining_seconds}
            locale={locale}
          />
        </div>

        {/* Status, Priority, Mood */}
        <div className='flex flex-wrap items-center gap-1.5'>
          <TicketStatusText status={ticket.status} locale={locale} />
          <BucketText bucket={ticket.queue_priority} locale={locale} />
          {ticket.customer_state && (
            <span className={`${SVR_TAG_BASE} bg-[#37474F]`}>
              {labelForState(ticket.customer_state, locale)}
            </span>
          )}
          {ticket.needs_human_review && (
            <span className={`${SVR_TAG_BASE} bg-[#EF6C00]`}>
              <AlertTriangle className='size-3 shrink-0' />
              {ticket.review_reason
                ? labelForReviewReason(ticket.review_reason, locale)
                : L('Needs Review', 'يحتاج مراجعة')}
            </span>
          )}
        </div>

        {/* Summary */}
        <p className='line-clamp-3 max-w-prose text-sm leading-relaxed text-foreground/90' dir='auto'>
          {formatTicketSummary(ticket, locale)}
        </p>
      </div>

      {/* Footer Zone */}
      <div className='flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3'>
        <div className='flex min-w-0 items-center gap-2 text-xs text-muted-foreground'>
          {!isSpecialist && (
            <span className='inline-flex items-center gap-1.5 truncate'>
              <User className='size-3.5 shrink-0' />
              <span className='truncate'>
                {ticket.assigned_agent_name || L('Unassigned', 'غير معين')}
              </span>
            </span>
          )}
          {typeof ticket.callback_attempts_count === 'number' && ticket.callback_attempts_count > 0 && (
            <span className='inline-flex items-center gap-1 font-mono tabular-nums'>
              <Clock className='size-3.5 shrink-0' />
              {L(`${ticket.callback_attempts_count} calls`, `${ticket.callback_attempts_count} مكالمات`)}
            </span>
          )}
        </div>

        <div className='flex items-center gap-2'>
          {canStartCall && (
            <Button size='sm' asChild>
              <Link to='/tickets/$id' params={{ id: ticket.id }} search={{ autostart: '1' }}>
                <PhoneCall className='size-3.5' />
                {ticket.status === 'follow_up'
                  ? L('Follow-Up Call', 'مكالمة متابعة')
                  : L('Start Callback', 'بدء المكالمة')}
              </Link>
            </Button>
          )}
          <Button size='sm' variant={canStartCall ? 'outline' : 'secondary'} asChild>
            <Link to='/tickets/$id' params={{ id: ticket.id }}>
              {L('Open Case', 'عرض التفاصيل')}
            </Link>
          </Button>
        </div>
      </div>
    </article>
  )
}
