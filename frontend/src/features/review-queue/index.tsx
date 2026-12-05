import { useCallback, useEffect, useState } from 'react'
import { Link } from '@tanstack/react-router'
import { AlertCircle, AlertTriangle, CheckCircle2, RefreshCw, UserCheck } from 'lucide-react'
import { toast } from 'sonner'
import { useSvr } from '@/context/svr-provider'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Main } from '@/components/layout/main'
import { SlaCountdownBadge } from '@/components/svr/sla-badge'
import { BucketText, PriorityScoreAvatar, TicketStatusText } from '@/components/svr/status-badges'
import { api, ApiError } from '@/lib/api'
import { UI_COPY, formatTicketSummary, labelForCategory, labelForReviewReason } from '@/lib/i18n'
import { formatUtcTimestamp } from '@/lib/taxonomy'
import type { AgentResponse, TicketSummary } from '@/lib/types'

const REVIEW_REASONS = [
  'low_confidence',
  'uncertain_transcript',
  'missing_label',
  'invalid_label',
  'no_eligible_agent',
  'kill_switch_active',
  'processing_error',
  'supervisor_requested',
]

export function ReviewQueuePage() {
  const { locale, wsVersion, refreshReviewBadge } = useSvr()
  const t = UI_COPY[locale]
  const isAr = locale === 'ar'
  const L = (en: string, ar: string) => (isAr ? ar : en)

  const [items, setItems] = useState<TicketSummary[]>([])
  const [agents, setAgents] = useState<AgentResponse[]>([])
  const [reasonFilter, setReasonFilter] = useState<string>('all')
  const [selectedAgent, setSelectedAgent] = useState<Record<string, string>>({})
  const [loading, setLoading] = useState(true)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    setError(null)
    try {
      const [ticketRes, agentRes] = await Promise.all([
        api.listTickets({
          needs_human_review: true,
          review_reason: reasonFilter === 'all' ? undefined : reasonFilter,
          limit: 50,
        }),
        api.listAgents(),
      ])
      setItems(ticketRes.items)
      setAgents(agentRes.filter((a) => a.active))
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : L('Failed to load Needs Review queue.', 'تعذر تحميل قائمة المراجعة.'))
    } finally {
      setLoading(false)
    }
  }, [reasonFilter, isAr])

  useEffect(() => {
    setLoading(true)
    void load()
  }, [load])

  useEffect(() => {
    if (wsVersion > 0) void load()
  }, [wsVersion, load])

  const handleAssignAndClear = async (ticket: TicketSummary) => {
    const chosen = selectedAgent[ticket.id] ?? ticket.assigned_agent_id ?? ''
    setBusyId(ticket.id)
    try {
      await api.patchTicket(ticket.id, {
        assigned_agent_id: chosen || undefined,
        needs_human_review: false,
        status: chosen ? 'ready' : undefined,
        note: 'Verified and assigned from Needs Review queue',
      })
      toast.success(
        L(
          `Case #${ticket.id.slice(0, 4).toUpperCase()} assigned and cleared from review.`,
          `تمت مراجعة وتوجيه الحالة #${ticket.id.slice(0, 4).toUpperCase()}.`
        )
      )
      await Promise.all([load(), refreshReviewBadge()])
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : L('Could not assign case.', 'تعذر توجيه الحالة.'))
    } finally {
      setBusyId(null)
    }
  }

  return (
    <Main>
      <div className='mb-6 flex flex-wrap items-center justify-between gap-3'>
        <div>
          <h1 className='text-2xl font-semibold tracking-tight'>
            {L('Cases Needing Supervisor Review', 'حالات تحتاج مراجعة المشرف')}
          </h1>
          <p className='mt-1 max-w-prose text-sm text-muted-foreground'>
            {L(
              'Customer cases requiring quick verification or manual specialist assignment.',
              'حالات عملاء تحتاج لتأكيد نوع الشكوى أو تعيينها يدويا لأحد موظفي القسم.'
            )}
          </p>
        </div>
        <Button variant='outline' size='sm' onClick={() => void load()} disabled={loading}>
          <RefreshCw className='size-4' />
          <span>{L('Refresh', 'تحديث')}</span>
        </Button>
      </div>

      <Card className='mb-6'>
        <CardContent className='flex flex-wrap items-center justify-between gap-3 pt-4'>
          <Select aria-label={L('Filter by review reason', 'تصفية حسب سبب المراجعة')} value={reasonFilter} onValueChange={setReasonFilter}>
            <SelectTrigger className='w-64' aria-label={L('Filter by review reason', 'تصفية حسب سبب المراجعة')}>
              <SelectValue placeholder={L('Filter by reason', 'تصفية حسب السبب')} />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value='all'>{t.allOption}</SelectItem>
              {REVIEW_REASONS.map((r) => (
                <SelectItem key={r} value={r}>
                  {labelForReviewReason(r, locale)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <span className='text-sm text-muted-foreground tabular-nums'>
            {items.length} {L('cases awaiting review', 'حالة في انتظار المراجعة')}
          </span>
        </CardContent>
      </Card>

      {error && (
        <Alert variant='destructive' className='mb-4'>
          <AlertCircle className='size-4' />
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {loading ? (
        <p className='py-8 text-sm text-muted-foreground'>{t.loading}</p>
      ) : items.length === 0 ? (
        <Card>
          <CardContent className='flex flex-col items-center gap-2 py-12 text-center'>
            <CheckCircle2 className='size-8 text-status-success' />
            <p className='text-sm font-medium'>
              {L('All cases are verified and assigned.', 'لا توجد حالات تنتظر المراجعة حاليا.')}
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className='grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3'>
          {items.map((ticket) => (
            <article
              key={ticket.id}
              className='flex min-h-[280px] flex-col justify-between gap-4 rounded-xl border border-border bg-card p-5'
            >
              <div className='space-y-3'>
                <div className='flex items-start justify-between gap-3'>
                  <div className='flex min-w-0 items-start gap-3'>
                    <PriorityScoreAvatar score={ticket.priority_score} bucket={ticket.queue_priority} size='md' />
                    <div className='min-w-0'>
                      <Link
                        to='/tickets/$id'
                        params={{ id: ticket.id }}
                        className='block truncate text-base font-medium hover:underline'
                      >
                        {labelForCategory(ticket.complaint_category, locale)}
                      </Link>
                      <div className='mt-1 flex items-center gap-2 text-xs text-muted-foreground tabular-nums'>
                        <span className='font-mono'>#{ticket.id.slice(0, 4).toUpperCase()}</span>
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

                <div className='flex flex-wrap items-center gap-1.5'>
                  <TicketStatusText status={ticket.status} locale={locale} />
                  <BucketText bucket={ticket.queue_priority} locale={locale} />
                  <span className='inline-flex items-center gap-1 rounded-md border border-status-warning/35 bg-status-warning-bg px-2 py-0.5 text-xs font-medium text-status-warning-fg'>
                    <AlertTriangle className='size-3.5 shrink-0' />
                    {labelForReviewReason(ticket.review_reason, locale)}
                  </span>
                </div>

                <p className='line-clamp-3 max-w-prose text-sm leading-relaxed text-foreground/90' dir='auto'>
                  {formatTicketSummary(ticket, locale)}
                </p>
              </div>

              <div className='space-y-2.5 border-t border-border pt-3'>
                <Select
                  aria-label={L('Select specialist', 'اختيار الموظف')}
                  value={selectedAgent[ticket.id] ?? ticket.assigned_agent_id ?? 'none'}
                  onValueChange={(val) =>
                    setSelectedAgent((prev) => ({
                      ...prev,
                      [ticket.id]: val === 'none' ? '' : val,
                    }))
                  }
                >
                  <SelectTrigger className='w-full' aria-label={L('Select specialist', 'اختيار الموظف')}>
                    <SelectValue placeholder={L('Assign Specialist', 'تعيين موظف')} />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value='none'>{t.unassignedOption}</SelectItem>
                    {agents.map((a) => (
                      <SelectItem key={a.id} value={a.id}>
                        {a.name} ({a.current_load}/{a.capacity})
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>

                <div className='flex items-center justify-between gap-2'>
                  <Button
                    size='sm'
                    disabled={busyId === ticket.id}
                    onClick={() => void handleAssignAndClear(ticket)}
                  >
                    <UserCheck className='size-4' />
                    {L('Assign & Approve', 'تعيين واعتماد')}
                  </Button>
                  <Button variant='outline' size='sm' asChild>
                    <Link to='/tickets/$id' params={{ id: ticket.id }}>
                      {L('Open Case', 'عرض الحالة')}
                    </Link>
                  </Button>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </Main>
  )
}
