import { useCallback, useEffect, useState } from 'react'
import { Link } from '@tanstack/react-router'
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  Check,
  Copy,
  RefreshCw,
  Volume2,
} from 'lucide-react'
import { toast } from 'sonner'
import { useSvr } from '@/context/svr-provider'
import { Alert, AlertDescription } from '@/components/ui/alert'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'
import { Main } from '@/components/layout/main'
import { CallbackRecorderPanel } from '@/components/svr/callback-recorder-panel'
import { SlaCountdownBadge } from '@/components/svr/sla-badge'
import { BucketText, PriorityScoreAvatar, TicketStatusText } from '@/components/svr/status-badges'
import { TicketCopilotDrawer } from '@/components/svr/ticket-copilot-drawer'
import { TicketPipelineTrack } from '@/components/svr/ticket-pipeline-track'
import { VoicemailAudioPlayer } from '@/components/svr/voicemail-audio-player'
import { api, apiUrl, ApiError } from '@/lib/api'
import {
  UI_COPY,
  labelForCategory,
  labelForChurn,
  labelForReviewReason,
  labelForState,
  labelForStatus,
  labelForUrgency,
} from '@/lib/i18n'
import {
  CHURN_RISKS,
  COMPLAINT_CATEGORIES,
  COMPLAINT_URGENCIES,
  CUSTOMER_STATES,
  formatDuration,
  formatUtcTimestamp,
} from '@/lib/taxonomy'
import type {
  AgentResponse,
  CorrectionPreviewResponse,
  TicketDetail,
} from '@/lib/types'

export function TicketDetailPage({
  ticketId,
  autoStart = false,
}: {
  ticketId: string
  autoStart?: boolean
}) {
  const { user, locale, wsVersion, refreshReviewBadge } = useSvr()
  const t = UI_COPY[locale]
  const isAr = locale === 'ar'
  const L = (en: string, ar: string) => (isAr ? ar : en)

  const [ticket, setTicket] = useState<TicketDetail | null>(null)
  const [agents, setAgents] = useState<AgentResponse[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [copied, setCopied] = useState(false)

  const [editCat, setEditCat] = useState('')
  const [editUrg, setEditUrg] = useState('')
  const [editState, setEditState] = useState('')
  const [editChurn, setEditChurn] = useState('')
  const [editNote, setEditNote] = useState('')
  const [preview, setPreview] = useState<CorrectionPreviewResponse | null>(null)
  const [confirmOpen, setConfirmOpen] = useState(false)

  const [reassignAgentId, setReassignAgentId] = useState('none')
  const [reassignNote, setReassignNote] = useState('')

  const isSupervisorOrAdmin = user?.role === 'supervisor' || user?.role === 'admin'
  const isAssignedSpecialist = Boolean(
    user?.role === 'agent' && user.linked_agent_id && ticket?.assigned_agent_id === user.linked_agent_id
  )

  const load = useCallback(async () => {
    setError(null)
    try {
      const detail = await api.getTicket(ticketId)
      setTicket(detail)
      setEditCat(detail.complaint_category || '')
      setEditUrg(detail.complaint_urgency || '')
      setEditState(detail.customer_state || '')
      setEditChurn(detail.churn_risk || '')
      setReassignAgentId(detail.assigned_agent_id || 'none')
      setPreview(null)
      if (isSupervisorOrAdmin) {
        const ag = await api.listAgents()
        setAgents(ag.filter((a) => a.active))
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : L('Failed to load case details.', 'تعذر تحميل تفاصيل الحالة.'))
    } finally {
      setLoading(false)
    }
  }, [ticketId, isSupervisorOrAdmin, isAr])

  useEffect(() => {
    void load()
  }, [load])

  useEffect(() => {
    if (wsVersion > 0) void load()
  }, [wsVersion, load])

  const handleCopyScript = async () => {
    if (!ticket?.suggested_script) return
    try {
      await navigator.clipboard.writeText(ticket.suggested_script)
      setCopied(true)
      toast.success(L('Opening greeting copied.', 'تم نسخ جملة الترحيب.'))
      window.setTimeout(() => setCopied(false), 2000)
    } catch {
      toast.error(L('Clipboard copy failed.', 'تعذر النسخ إلى الحافظة.'))
    }
  }

  const handlePreview = async () => {
    if (!ticket) return
    setBusy(true)
    try {
      const res = await api.previewCorrection(ticket.id, {
        complaint_category: editCat || null,
        complaint_urgency: editUrg || null,
        customer_state: editState || null,
        churn_risk: editChurn || null,
      })
      setPreview(res)
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : L('Preview failed.', 'تعذر المعاينة.'))
    } finally {
      setBusy(false)
    }
  }

  const handleApplyCorrection = async () => {
    if (!ticket) return
    setBusy(true)
    setConfirmOpen(false)
    try {
      await api.applyCorrection(ticket.id, {
        complaint_category: editCat || null,
        complaint_urgency: editUrg || null,
        customer_state: editState || null,
        churn_risk: editChurn || null,
        apply_recommended_route: true,
        clear_human_review: true,
        note: editNote.trim() || undefined,
      })
      toast.success(L('Case details updated and assigned.', 'تم تحديث بيانات الحالة وتوجيهها بنجاح.'))
      setEditNote('')
      await Promise.all([load(), refreshReviewBadge()])
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : L('Update failed.', 'تعذر حفظ التعديلات.'))
    } finally {
      setBusy(false)
    }
  }

  const handleReassign = async (unassign: boolean) => {
    if (!ticket) return
    setBusy(true)
    try {
      await api.patchTicket(ticket.id, {
        assigned_agent_id: unassign || reassignAgentId === 'none' ? undefined : reassignAgentId,
        unassign,
        needs_human_review: false,
        note: reassignNote.trim() || undefined,
      })
      toast.success(
        unassign
          ? L('Case moved back to Unassigned.', 'تمت إزالة تعيين الحالة.')
          : L('Case reassigned cleanly.', 'تم تحويل الحالة للموظف بنجاح.')
      )
      setReassignNote('')
      await Promise.all([load(), refreshReviewBadge()])
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : L('Reassignment failed.', 'تعذر إعادة التحويل.'))
    } finally {
      setBusy(false)
    }
  }

  const handleCloseCase = async () => {
    if (!ticket) return
    setBusy(true)
    try {
      await api.patchTicket(ticket.id, { status: 'closed' })
      toast.success(L(`Case moved to ${labelForStatus('closed', locale)}.`, 'تم إغلاق الحالة بنجاح.'))
      await load()
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : L('Could not close case.', 'تعذر إغلاق الحالة.'))
    } finally {
      setBusy(false)
    }
  }

  const backHref = user?.role === 'agent' ? '/my-tickets' : '/dashboard'

  if (loading && !ticket) {
    return (
      <Main>
        <p className='py-8 text-sm text-muted-foreground'>{t.loading}</p>
      </Main>
    )
  }

  if (error || !ticket) {
    return (
      <Main>
        <Alert variant='destructive'>
          <AlertCircle className='size-4' />
          <AlertDescription>{error || L('Case not found.', 'الحالة غير موجودة.')}</AlertDescription>
        </Alert>
        <Button variant='outline' className='mt-4' asChild>
          <Link to={backHref}>
            <ArrowLeft className='size-4 rtl:rotate-180' />
            {t.backToQueue}
          </Link>
        </Button>
      </Main>
    )
  }

  return (
    <Main>
      {/* Top Case Header */}
      <div className='mb-6 flex flex-wrap items-start justify-between gap-3'>
        <div className='flex items-start gap-3'>
          <PriorityScoreAvatar score={ticket.priority_score} bucket={ticket.queue_priority} size='lg' />
          <div>
            <div className='flex flex-wrap items-center gap-2'>
              <h1 className='text-2xl font-semibold tracking-tight'>
                {ticket.complaint_category
                  ? labelForCategory(ticket.complaint_category, locale)
                  : L('Customer Inquiry', 'استفسار عميل')}{' '}
                <span className='font-mono text-base font-normal text-muted-foreground'>
                  #{ticket.id.slice(0, 4).toUpperCase()}
                </span>
              </h1>
              <TicketStatusText status={ticket.status} locale={locale} />
              <BucketText bucket={ticket.queue_priority} locale={locale} />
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
            <p className='mt-1 text-xs text-muted-foreground tabular-nums'>
              {L('Assigned to:', 'المختص:')} <strong>{ticket.assigned_agent_name || t.unassignedOption}</strong> ·{' '}
              {formatDuration(ticket.duration_seconds)} · {formatUtcTimestamp(ticket.created_at, locale)}
            </p>
          </div>
        </div>

        <div className='flex flex-wrap items-center gap-2'>
          <Button variant='outline' size='sm' asChild>
            <Link to={backHref}>
              <ArrowLeft className='size-4 rtl:rotate-180' />
              {L('Back', 'رجوع')}
            </Link>
          </Button>
          <Button variant='outline' size='sm' onClick={() => void load()} disabled={busy}>
            <RefreshCw className='size-4' />
            {L('Refresh', 'تحديث')}
          </Button>
          {ticket.status === 'resolved' && isSupervisorOrAdmin && (
            <Button size='sm' variant='secondary' disabled={busy} onClick={() => void handleCloseCase()}>
              {L('Archive Case', 'إغلاق وأرشفة الحالة')}
            </Button>
          )}
        </div>
      </div>

      {ticket.needs_human_review && (
        <Alert className='mb-4 border-status-warning/40 bg-status-warning-bg text-status-warning-fg'>
          <AlertTriangle className='size-4 text-status-warning' />
          <AlertDescription>
            <strong>{L('Supervisor Review Needed:', 'يحتاج مراجعة المشرف:')}</strong>{' '}
            {labelForReviewReason(ticket.review_reason, locale)}
          </AlertDescription>
        </Alert>
      )}

      {/* Case Pipeline Stations Track (Intake -> Resolution Time per Station) */}
      {ticket.pipeline_stations && ticket.pipeline_stations.length > 0 && (
        <TicketPipelineTrack stations={ticket.pipeline_stations} locale={locale} />
      )}

      {/* Clean 8 / 4 Content Layout */}
      <div className='grid grid-cols-1 gap-4 lg:grid-cols-12'>
        {/* Main Column */}
        <div className='space-y-4 lg:col-span-8'>
          <CallbackRecorderPanel
            ticket={ticket}
            locale={locale}
            canManageCallbacks={isAssignedSpecialist}
            autoStart={autoStart && isAssignedSpecialist}
            onChanged={load}
          />

          {/* Customer Voicemail Audio & Transcript */}
          <Card>
            <CardHeader>
              <CardTitle className='flex items-center gap-2 text-base font-medium'>
                <Volume2 className='size-4 text-muted-foreground' />
                <span>{L('Customer Voicemail', 'رسالة العميل الصوتية')}</span>
              </CardTitle>
              <CardDescription>
                {L('Listen to the original customer voice message and read what they asked for.', 'استمع إلى رسالة العميل الصوتية واقرأ نص الشكوى.')}
              </CardDescription>
            </CardHeader>
            <CardContent className='space-y-4'>
              <VoicemailAudioPlayer
                src={apiUrl(ticket.audio_url)}
                initialDurationSeconds={ticket.duration_seconds}
              />
              <div className='rounded-lg border border-border bg-surface-1 p-4'>
                <div className='mb-1.5 text-xs font-medium text-muted-foreground'>
                  {L('Customer Message', 'نص الرسالة')}
                </div>
                <p
                  className='max-w-prose text-base leading-relaxed text-foreground'
                  dir={ticket.transcript ? 'rtl' : 'ltr'}
                >
                  {ticket.transcript || L('No voicemail transcript available yet.', 'لا يتوفر نص مكتوب لهذه الرسالة حاليا.')}
                </p>
              </div>
            </CardContent>
          </Card>

          {/* Call Guide */}
          <Card>
            <CardHeader>
              <CardTitle className='text-base font-medium'>
                {L('Call Guide', 'دليل المكالمة')}
              </CardTitle>
              <CardDescription>
                {t.neverSentAuto}
              </CardDescription>
            </CardHeader>
            <CardContent className='space-y-4 text-sm'>
              <div>
                <div className='text-xs font-medium text-muted-foreground'>
                  {L('Customer Request Summary', 'ملخص طلب العميل')}
                </div>
                <p className='mt-1 max-w-prose leading-relaxed' dir='auto'>
                  {ticket.customer_request || ticket.summary || '-'}
                </p>
              </div>

              <div className='border-t border-border pt-4'>
                <div className='flex items-center justify-between gap-2'>
                  <span className='text-xs font-medium text-muted-foreground'>
                    {L('Suggested Opening Greeting', 'جملة الترحيب المقترحة للمكالمة')}
                  </span>
                  <Button
                    type='button'
                    variant='outline'
                    size='sm'
                    disabled={!ticket.suggested_script}
                    onClick={() => void handleCopyScript()}
                  >
                    {copied ? <Check className='size-3.5' /> : <Copy className='size-3.5' />}
                    {copied ? t.copied : t.copyScript}
                  </Button>
                </div>
                <p
                  className='mt-2 rounded-lg border border-border bg-surface-1 p-3.5 text-base leading-relaxed'
                  dir='rtl'
                >
                  {ticket.suggested_script || '-'}
                </p>
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Sidebar Column */}
        <div className='space-y-4 lg:col-span-4'>
          <Card>
            <CardHeader>
              <CardTitle className='text-base font-medium'>
                {L('Case Details', 'بيانات الحالة')}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <dl className='divide-y divide-border text-sm'>
                <div className='flex items-center justify-between gap-3 py-2.5'>
                  <dt className='text-xs text-muted-foreground'>{L('Issue Type', 'نوع الشكوى')}</dt>
                  <dd className='font-medium'>{labelForCategory(ticket.complaint_category, locale)}</dd>
                </div>
                <div className='flex items-center justify-between gap-3 py-2.5'>
                  <dt className='text-xs text-muted-foreground'>{L('Urgency', 'درجة الاستعجال')}</dt>
                  <dd className='font-medium'>{labelForUrgency(ticket.complaint_urgency, locale)}</dd>
                </div>
                <div className='flex items-center justify-between gap-3 py-2.5'>
                  <dt className='text-xs text-muted-foreground'>{L('Customer Mood', 'حالة العميل')}</dt>
                  <dd className='font-medium'>{labelForState(ticket.customer_state, locale)}</dd>
                </div>
                <div className='flex items-center justify-between gap-3 py-2.5'>
                  <dt className='text-xs text-muted-foreground'>{L('Retention Risk', 'خطر فقد العميل')}</dt>
                  <dd className='font-medium'>{labelForChurn(ticket.churn_risk, locale)}</dd>
                </div>
                <div className='flex items-center justify-between gap-3 py-2.5'>
                  <dt className='text-xs text-muted-foreground'>{L('Specialist', 'الموظف المختص')}</dt>
                  <dd className='font-medium'>{ticket.assigned_agent_name || t.unassignedOption}</dd>
                </div>
                <div className='flex items-center justify-between gap-3 py-2.5'>
                  <dt className='text-xs text-muted-foreground'>{L('Received', 'وقت الاستلام')}</dt>
                  <dd className='font-mono text-xs tabular-nums'>
                    {formatUtcTimestamp(ticket.created_at, locale)}
                  </dd>
                </div>
              </dl>
            </CardContent>
          </Card>

          {isSupervisorOrAdmin && (
            <>
              <Card>
                <CardHeader>
                  <CardTitle className='text-base font-medium'>
                    {L('Reassign Specialist', 'تحويل لموظف آخر')}
                  </CardTitle>
                  <CardDescription>
                    {L('Assign this case to an available specialist in the team.', 'إسناد الحالة لأحد الموظفين المتاحين في الفريق.')}
                  </CardDescription>
                </CardHeader>
                <CardContent className='space-y-3'>
                  <div className='grid gap-1.5'>
                    <Label htmlFor='reassign-agent-select'>{L('Specialist', 'الموظف المختص')}</Label>
                    <Select aria-label={L('Select specialist', 'اختيار الموظف')} value={reassignAgentId} onValueChange={setReassignAgentId}>
                      <SelectTrigger id='reassign-agent-select' aria-label={L('Select specialist', 'اختيار الموظف')}>
                        <SelectValue />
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
                  </div>

                  <div className='grid gap-1.5'>
                    <Label htmlFor='reassign-note-input'>{L('Note (optional)', 'سبب التحويل (اختياري)')}</Label>
                    <Textarea
                      id='reassign-note-input'
                      rows={2}
                      value={reassignNote}
                      onChange={(ev) => setReassignNote(ev.target.value)}
                      placeholder={L('Reason for reassignment', 'سبب تحويل الحالة')}
                    />
                  </div>

                  <div className='flex flex-wrap gap-2'>
                    <Button
                      type='button'
                      size='sm'
                      disabled={busy || reassignAgentId === 'none'}
                      onClick={() => void handleReassign(false)}
                    >
                      {L('Save Assignment', 'حفظ التوجيه')}
                    </Button>
                    <Button
                      type='button'
                      size='sm'
                      variant='outline'
                      disabled={busy}
                      onClick={() => void handleReassign(true)}
                    >
                      {L('Unassign', 'إلغاء التعيين')}
                    </Button>
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className='text-base font-medium'>
                    {L('Update Case Classification', 'تصحيح تصنيف الحالة')}
                  </CardTitle>
                  <CardDescription>
                    {L('Adjust issue details if needed and recalculate priority.', 'تعديل بيانات الشكوى عند الحاجة وإعادة ترتيب الأولوية.')}
                  </CardDescription>
                </CardHeader>
                <CardContent className='space-y-3'>
                  <div className='grid gap-3'>
                    <div className='grid gap-1.5'>
                      <Label htmlFor='edit-category'>{L('Issue Type', 'نوع الشكوى')}</Label>
                      <Select aria-label={L('Issue Type', 'نوع الشكوى')} value={editCat} onValueChange={setEditCat}>
                        <SelectTrigger id='edit-category' aria-label={L('Issue Type', 'نوع الشكوى')}>
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {COMPLAINT_CATEGORIES.map((c) => (
                            <SelectItem key={c} value={c}>
                              {labelForCategory(c, locale)}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                    <div className='grid gap-1.5'>
                      <Label htmlFor='edit-urgency'>{L('Urgency', 'درجة الاستعجال')}</Label>
                      <Select aria-label={L('Urgency', 'درجة الاستعجال')} value={editUrg} onValueChange={setEditUrg}>
                        <SelectTrigger id='edit-urgency' aria-label={L('Urgency', 'درجة الاستعجال')}>
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {COMPLAINT_URGENCIES.map((u) => (
                            <SelectItem key={u} value={u}>
                              {labelForUrgency(u, locale)}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                    <div className='grid gap-1.5'>
                      <Label htmlFor='edit-state'>{L('Customer Mood', 'حالة العميل')}</Label>
                      <Select aria-label={L('Customer Mood', 'حالة العميل')} value={editState} onValueChange={setEditState}>
                        <SelectTrigger id='edit-state' aria-label={L('Customer Mood', 'حالة العميل')}>
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {CUSTOMER_STATES.filter((st) => st !== 'unclear').map((st: string) => (
                            <SelectItem key={st} value={st}>
                              {labelForState(st, locale)}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                    <div className='grid gap-1.5'>
                      <Label htmlFor='edit-churn'>{L('Retention Risk', 'خطر فقد العميل')}</Label>
                      <Select aria-label={L('Retention Risk', 'خطر فقد العميل')} value={editChurn} onValueChange={setEditChurn}>
                        <SelectTrigger id='edit-churn' aria-label={L('Retention Risk', 'خطر فقد العميل')}>
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {CHURN_RISKS.map((ch) => (
                            <SelectItem key={ch} value={ch}>
                              {labelForChurn(ch, locale)}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                    <div className='grid gap-1.5'>
                      <Label htmlFor='edit-supervisor-note'>{L('Supervisor Note', 'ملاحظة المشرف')}</Label>
                      <Textarea
                        id='edit-supervisor-note'
                        rows={2}
                        value={editNote}
                        onChange={(ev) => setEditNote(ev.target.value)}
                        placeholder={L('Optional supervisor note', 'ملاحظة اختيارية')}
                      />
                    </div>
                  </div>

                  {preview && (
                    <Alert>
                      <AlertDescription className='space-y-1 text-xs'>
                        <div>
                          <strong>{L('Updated Priority:', 'الأولوية الجديدة:')}</strong>{' '}
                          {preview.priority_score ?? '-'} ({preview.queue_priority || '-'})
                        </div>
                        <div>
                          <strong>{L('Recommended Specialist:', 'الموظف المقترح:')}</strong>{' '}
                          {preview.recommended_agent_name || t.unassignedOption}
                        </div>
                      </AlertDescription>
                    </Alert>
                  )}

                  <div className='flex flex-wrap gap-2'>
                    <Button type='button' size='sm' variant='outline' disabled={busy} onClick={() => void handlePreview()}>
                      {t.previewCorrection}
                    </Button>
                    <Button type='button' size='sm' disabled={busy} onClick={() => setConfirmOpen(true)}>
                      {t.confirmCorrection}
                    </Button>
                  </div>
                </CardContent>
              </Card>
            </>
          )}
        </div>
      </div>

      <AlertDialog open={confirmOpen} onOpenChange={setConfirmOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>
              {L('Save Updated Case Details?', 'حفظ التعديلات وتحديث الأولوية؟')}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {L(
                'Case priority and specialist assignment will update automatically based on your changes.',
                'سيتم تحديث أولوية الحالة والموظف المقترح تلقائيا بناء على التعديلات.'
              )}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{t.cancel}</AlertDialogCancel>
            <AlertDialogAction onClick={() => void handleApplyCorrection()}>
              {t.saveChanges}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      {user?.role === 'agent' && (
        <TicketCopilotDrawer ticket={ticket} locale={locale} wsVersion={wsVersion} />
      )}
    </Main>
  )
}
