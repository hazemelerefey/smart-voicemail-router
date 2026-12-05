import { useCallback, useEffect, useRef, useState } from 'react'
import {
  CheckCircle2,
  Clock,
  FileAudio,
  History,
  Loader2,
  Mic,
  PhoneCall,
  PhoneOff,
  Square,
  Upload,
} from 'lucide-react'
import { toast } from 'sonner'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { VoicemailAudioPlayer } from '@/components/svr/voicemail-audio-player'
import { api, apiUrl, ApiError } from '@/lib/api'
import { type Locale, labelForCategory, labelForStatus } from '@/lib/i18n'
import { formatDuration, formatUtcTimestamp } from '@/lib/taxonomy'
import type { CallbackCallResponse, TicketDetail } from '@/lib/types'
import {
  BrowserWavRecorder,
  CALLBACK_MAX_RECORDING_SECONDS,
  MicrophoneError,
} from '@/lib/wavRecorder'

function formatTimer(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds))
  const m = Math.floor(s / 60)
  const rem = s % 60
  return `${m}:${rem.toString().padStart(2, '0')}`
}

const PROCESSING_STATES = new Set(['pending', 'queued', 'recording', 'diarizing', 'transcribing', 'analyzing'])

function friendlyProcessingLabel(status: string, isAr: boolean): string {
  switch (status) {
    case 'queued':
    case 'pending':
      return isAr ? 'قيد التجهيز' : 'Queued'
    case 'diarizing':
      return isAr ? 'فصل صوت الموظف والعميل' : 'Separating voices'
    case 'transcribing':
      return isAr ? 'تفريغ الحوار الصوتي' : 'Writing call transcript'
    case 'analyzing':
      return isAr ? 'إعداد ملخص المكالمة' : 'Building call summary'
    case 'completed':
      return isAr ? 'جاهز' : 'Ready'
    case 'failed':
      return isAr ? 'تعذر التحليل' : 'Processing issue'
    default:
      return status
  }
}

export function CallbackRecorderPanel({
  ticket,
  locale,
  canManageCallbacks,
  autoStart = false,
  onChanged,
}: {
  ticket: TicketDetail
  locale: Locale
  canManageCallbacks: boolean
  autoStart?: boolean
  onChanged: () => Promise<void> | void
}) {
  const isAr = locale === 'ar'
  const L = (en: string, ar: string) => (isAr ? ar : en)

  const [calls, setCalls] = useState<CallbackCallResponse[]>([])
  const [loadingCalls, setLoadingCalls] = useState(true)
  const [busy, setBusy] = useState(false)

  const [recording, setRecording] = useState(false)
  const [elapsedSec, setElapsedSec] = useState(0)
  const [levelRms, setLevelRms] = useState(0)
  const [stagedFile, setStagedFile] = useState<File | null>(null)
  const [stagedDuration, setStagedDuration] = useState(0)
  const [stagedPreviewUrl, setStagedPreviewUrl] = useState<string | null>(null)
  const [note, setNote] = useState('')

  const recorderRef = useRef<BrowserWavRecorder | null>(null)
  const timerRef = useRef<number | null>(null)
  const fileInputRef = useRef<HTMLInputElement | null>(null)
  const autoStartedRef = useRef(false)

  const loadCalls = useCallback(async () => {
    try {
      const list = await api.listTicketCallbacks(ticket.id)
      setCalls(list)
    } catch (err) {
      if (!(err instanceof ApiError && err.status === 403)) {
        toast.error(err instanceof ApiError ? err.detail : L('Failed to load calls.', 'تعذر تحميل سجل المكالمات.'))
      }
    } finally {
      setLoadingCalls(false)
    }
  }, [ticket.id, isAr])

  useEffect(() => {
    void loadCalls()
  }, [loadCalls, ticket.status, ticket.callback_attempts_count])

  // Poll every 2.5s while a recorded callback is still being separated & transcribed
  useEffect(() => {
    const hasPendingCall = calls.some(
      (c) => c.outcome !== 'in_call' && c.outcome !== 'cancelled' && PROCESSING_STATES.has(c.processing_status)
    )
    if (!hasPendingCall) return
    const id = window.setInterval(() => {
      void loadCalls()
    }, 2500)
    return () => window.clearInterval(id)
  }, [calls, loadCalls])

  useEffect(() => {
    return () => {
      if (timerRef.current !== null) {
        window.clearInterval(timerRef.current)
      }
      recorderRef.current?.abort()
    }
  }, [])

  useEffect(() => {
    return () => {
      if (stagedPreviewUrl) {
        URL.revokeObjectURL(stagedPreviewUrl)
      }
    }
  }, [stagedPreviewUrl])

  const activeCall = calls.find((c) => c.outcome === 'in_call') || null
  const canStartCall =
    canManageCallbacks &&
    !activeCall &&
    (ticket.status === 'ready' || ticket.status === 'follow_up' || ticket.status === 'in_progress')

  const clearStagedAudio = () => {
    if (stagedPreviewUrl) URL.revokeObjectURL(stagedPreviewUrl)
    setStagedFile(null)
    setStagedDuration(0)
    setStagedPreviewUrl(null)
  }

  const stopRecording = useCallback(async (): Promise<File | null> => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current)
      timerRef.current = null
    }
    setRecording(false)
    setLevelRms(0)
    const rec = recorderRef.current
    if (!rec) return null
    try {
      const res = await rec.stop()
      setStagedFile(res.file)
      setStagedDuration(res.durationSeconds)
      setStagedPreviewUrl((prev) => {
        if (prev) URL.revokeObjectURL(prev)
        return URL.createObjectURL(res.blob)
      })
      toast.success(
        L(
          `Captured ${formatDuration(res.durationSeconds)} call recording.`,
          `تم تسجيل مكالمة بطول ${formatDuration(res.durationSeconds)}.`
        )
      )
      return res.file
    } catch (err) {
      toast.error(err instanceof Error ? err.message : L('Recording stopped without audio.', 'توقف التسجيل بدون صوت.'))
      return null
    }
  }, [isAr])

  const startRecording = useCallback(async () => {
    if (recording) return
    clearStagedAudio()
    const rec = new BrowserWavRecorder()
    recorderRef.current = rec
    try {
      await rec.start({
        filePrefix: `callback-${ticket.id.slice(0, 8)}`,
        onLevel: (rms) => setLevelRms(Math.min(1, rms * 5)),
      })
      setRecording(true)
      setElapsedSec(0)
      timerRef.current = window.setInterval(() => {
        setElapsedSec((prev) => {
          const next = prev + 1
          if (next >= CALLBACK_MAX_RECORDING_SECONDS) {
            void stopRecording()
          }
          return next
        })
      }, 1000)
    } catch (err) {
      const msg =
        err instanceof MicrophoneError || err instanceof Error
          ? err.message
          : L('Microphone access failed. You can still attach a recording file.', 'تعذر فتح الميكروفون، يمكنك إرفاق ملف صوتي.')
      toast.error(msg)
    }
  }, [recording, ticket.id, isAr, stopRecording])

  const handleStartCallback = useCallback(async () => {
    setBusy(true)
    try {
      await api.startCallback(ticket.id)
      toast.success(L('Call started and recording from microphone.', 'تم بدء المكالمة وتشغيل التسجيل الصوتي.'))
      await startRecording()
      await Promise.all([loadCalls(), Promise.resolve(onChanged())])
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : L('Could not start call.', 'تعذر بدء المكالمة.'))
    } finally {
      setBusy(false)
    }
  }, [ticket.id, isAr, startRecording, loadCalls, onChanged])

  // Auto-start call + recording when routed from ticket square card (?autostart=1)
  useEffect(() => {
    if (autoStart && canStartCall && !loadingCalls && !autoStartedRef.current) {
      autoStartedRef.current = true
      void handleStartCallback()
    }
  }, [autoStart, canStartCall, loadingCalls, handleStartCallback])

  const handleFinishCallback = async (outcome: 'resolved' | 'follow_up') => {
    if (!activeCall) return
    setBusy(true)
    try {
      let audioToUpload: File | null = stagedFile
      if (recording) {
        const stoppedFile = await stopRecording()
        if (stoppedFile) {
          audioToUpload = stoppedFile
        }
      }
      await api.finishCallback(ticket.id, activeCall.id, {
        outcome,
        specialistNote: note.trim(),
        file: audioToUpload,
      })
      toast.success(
        outcome === 'resolved'
          ? L('Call saved and case marked Resolved.', 'تم حفظ المكالمة وإغلاق الشكوى كمحلولة.')
          : L('Call saved and case moved to Follow-Up.', 'تم حفظ المكالمة ونقل الشكوى لقائمة المتابعة.')
      )
      setNote('')
      clearStagedAudio()
      await Promise.all([loadCalls(), Promise.resolve(onChanged())])
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : L('Failed to save call.', 'تعذر حفظ المكالمة.'))
    } finally {
      setBusy(false)
    }
  }

  const handleCancelCallback = async () => {
    if (!activeCall) return
    if (recording) {
      if (timerRef.current !== null) {
        window.clearInterval(timerRef.current)
        timerRef.current = null
      }
      recorderRef.current?.abort()
      setRecording(false)
      setLevelRms(0)
    }
    setBusy(true)
    try {
      await api.cancelCallback(ticket.id, activeCall.id)
      clearStagedAudio()
      setNote('')
      toast.info(L('Call cancelled.', 'تم إلغاء المكالمة.'))
      await Promise.all([loadCalls(), Promise.resolve(onChanged())])
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : L('Failed to cancel call.', 'تعذر إلغاء المكالمة.'))
    } finally {
      setBusy(false)
    }
  }

  const finishedCalls = calls.filter((c) => c.outcome !== 'in_call' && c.outcome !== 'cancelled')

  return (
    <Card className='mb-4'>
      <CardHeader className='flex flex-row flex-wrap items-start justify-between gap-3'>
        <div>
          <CardTitle className='flex items-center gap-2 text-base font-medium'>
            <PhoneCall className='size-4 text-muted-foreground' />
            <span>
              {canManageCallbacks
                ? L('Customer Callback Studio', 'استوديو معاودة الاتصال')
                : L('Recorded Calls & Conversation History', 'سجل المكالمات والحوار الموثق')}
            </span>
            {typeof ticket.callback_attempts_count === 'number' && ticket.callback_attempts_count > 0 && (
              <span className='font-mono text-xs tabular-nums text-muted-foreground'>
                ({L(`${ticket.callback_attempts_count} attempts`, `${ticket.callback_attempts_count} محاولات`)})
              </span>
            )}
          </CardTitle>
          <CardDescription>
            {canManageCallbacks
              ? L(
                  'Click Start Callback to record your conversation with the customer, then finish as Resolved or Needs Follow-Up.',
                  'اضغط بدء المكالمة لتسجيل الحوار مع العميل، ثم اختر تم الحل أو يحتاج متابعة.'
                )
              : L(
                  'Read-only call recordings and separated customer/specialist conversation history.',
                  'سجل القراءة فقط لتسجيلات المكالمات والحوار المفصول بين الموظف والعميل.'
                )}
          </CardDescription>
        </div>

        {canStartCall && (
          <Button size='sm' disabled={busy} onClick={() => void handleStartCallback()}>
            <PhoneCall className='size-4' />
            {ticket.status === 'follow_up'
              ? L('Start Follow-Up Call', 'بدء مكالمة متابعة')
              : L('Start Callback', 'بدء المكالمة')}
          </Button>
        )}
      </CardHeader>

      <CardContent className='space-y-4'>
        {activeCall && canManageCallbacks && (
          <div className='space-y-4 rounded-xl border border-border bg-surface-1 p-4'>
            <div className='flex flex-wrap items-center justify-between gap-2'>
              <div className='flex items-center gap-2 text-sm font-medium'>
                <Badge className='bg-status-info-bg text-status-info-fg'>
                  {L(`Active Call #${activeCall.attempt_number}`, `مكالمة نشطة #${activeCall.attempt_number}`)}
                </Badge>
                {recording && (
                  <span className='inline-flex items-center gap-1.5 font-mono text-xs tabular-nums text-status-urgent-fg'>
                    <span className='size-2 rounded-full bg-status-urgent' />
                    {L('Recording', 'جاري التسجيل')} {formatTimer(elapsedSec)}
                  </span>
                )}
              </div>
              <Button
                type='button'
                size='sm'
                variant='ghost'
                disabled={busy}
                onClick={() => void handleCancelCallback()}
              >
                <PhoneOff className='size-3.5' />
                {L('Cancel Call', 'إلغاء المكالمة')}
              </Button>
            </div>

            {/* Record or Upload Controls */}
            <div className='flex flex-wrap items-center gap-2'>
              {!recording ? (
                <Button
                  type='button'
                  size='sm'
                  variant='outline'
                  disabled={busy}
                  onClick={() => void startRecording()}
                >
                  <Mic className='size-4 text-status-urgent-fg' />
                  {stagedFile
                    ? L('Re-record Mic', 'إعادة التسجيل')
                    : L('Record Call Mic', 'تسجيل من الميكروفون')}
                </Button>
              ) : (
                <Button
                  type='button'
                  size='sm'
                  variant='destructive'
                  onClick={() => void stopRecording()}
                >
                  <Square className='size-3.5' />
                  {L(`Pause Mic (${formatTimer(elapsedSec)})`, `إيقاف مؤقت (${formatTimer(elapsedSec)})`)}
                </Button>
              )}

              <input
                ref={fileInputRef}
                type='file'
                accept='.wav,.mp3,.m4a,audio/wav,audio/mpeg,audio/mp4'
                className='sr-only'
                aria-label={L('Attach call audio file', 'إرفاق ملف تسجيل مكالمة')}
                onChange={(e) => {
                  const chosen = e.target.files?.[0] || null
                  if (chosen) {
                    clearStagedAudio()
                    setStagedFile(chosen)
                    setStagedPreviewUrl(URL.createObjectURL(chosen))
                    toast.info(L(`Attached ${chosen.name}`, `تم إرفاق ${chosen.name}`))
                  }
                  e.target.value = ''
                }}
              />
              <Button
                type='button'
                size='sm'
                variant='outline'
                disabled={busy || recording}
                onClick={() => fileInputRef.current?.click()}
              >
                <Upload className='size-4' />
                {L('Upload Recording', 'رفع ملف صوتي')}
              </Button>

              {recording && (
                <div className='flex min-w-[140px] flex-1 items-center gap-2'>
                  <div className='h-2 flex-1 overflow-hidden rounded-full bg-muted'>
                    <div
                      className='h-full bg-status-urgent transition-[width] duration-75 motion-reduce:transition-none'
                      style={{ width: `${Math.round(levelRms * 100)}%` }}
                    />
                  </div>
                </div>
              )}
            </div>

            {stagedFile && (
              <div className='space-y-2 rounded-lg border border-border bg-card p-3'>
                <div className='flex flex-wrap items-center justify-between gap-2 text-xs'>
                  <span className='flex items-center gap-1.5 font-medium'>
                    <FileAudio className='size-3.5 text-muted-foreground' />
                    <span>{L('Recorded Call Audio', 'تسجيل المكالمة الجاهز')}</span>
                    {stagedDuration > 0 && (
                      <span className='font-mono tabular-nums text-muted-foreground'>
                        ({formatDuration(stagedDuration)})
                      </span>
                    )}
                  </span>
                  <Button type='button' size='sm' variant='ghost' onClick={clearStagedAudio}>
                    {L('Remove', 'حذف')}
                  </Button>
                </div>
                {stagedPreviewUrl && (
                  <VoicemailAudioPlayer src={stagedPreviewUrl} initialDurationSeconds={stagedDuration} />
                )}
              </div>
            )}

            <div className='space-y-1.5'>
              <Label htmlFor={`callback-note-${ticket.id}`} className='text-xs font-medium text-muted-foreground'>
                {L('Call Summary / Follow-Up Note (optional)', 'ملخص المكالمة أو خطوة المتابعة (اختياري)')}
              </Label>
              <Textarea
                id={`callback-note-${ticket.id}`}
                rows={2}
                value={note}
                onChange={(e) => setNote(e.target.value)}
                placeholder={L(
                  'Write what was fixed or what still needs follow-up',
                  'اكتب ما تم الاتفاق عليه مع العميل أو سبب المتابعة'
                )}
              />
            </div>

            <div className='flex flex-wrap items-center justify-end gap-2 pt-1'>
              <Button
                type='button'
                size='sm'
                variant='outline'
                disabled={busy}
                className='border-status-warning/40 text-status-warning-fg hover:bg-status-warning-bg'
                onClick={() => void handleFinishCallback('follow_up')}
              >
                <Clock className='size-4' />
                {recording
                  ? L('End Call & Needs Follow-Up', 'إنهاء وحفظ تحت المتابعة')
                  : L('Needs Follow-Up', 'يحتاج متابعة')}
              </Button>
              <Button
                type='button'
                size='sm'
                disabled={busy}
                className='bg-status-success text-white hover:bg-status-success/90'
                onClick={() => void handleFinishCallback('resolved')}
              >
                <CheckCircle2 className='size-4' />
                {recording
                  ? L('End Call & Mark Resolved', 'إنهاء وحفظ تم الحل')
                  : L('Mark Resolved', 'تم الحل')}
              </Button>
            </div>
          </div>
        )}

        {/* Callback History Timeline */}
        <div className='space-y-2'>
          <div className='flex items-center gap-2 text-xs font-medium text-muted-foreground'>
            <History className='size-3.5' />
            <span>{L('Previous Calls & Transcripts', 'المكالمات السابقة والنص المفرغ')}</span>
          </div>
          {loadingCalls ? (
            <p className='text-xs text-muted-foreground'>{L('Loading calls...', 'جاري تحميل سجل المكالمات...')}</p>
          ) : finishedCalls.length === 0 ? (
            <p className='rounded-lg border border-dashed p-3 text-xs text-muted-foreground'>
              {L('No completed callbacks recorded for this case yet.', 'لا توجد مكالمات مكتملة مسجلة لهذه الحالة حتى الآن.')}
            </p>
          ) : (
            <div className='space-y-3'>
              {finishedCalls.map((call) => {
                const isProcessing = PROCESSING_STATES.has(call.processing_status)
                return (
                  <div key={call.id} className='space-y-3 rounded-xl border border-border bg-surface-1 p-3.5 text-sm'>
                    <div className='flex flex-wrap items-center justify-between gap-2'>
                      <div className='flex flex-wrap items-center gap-2'>
                        <span className='font-mono text-xs font-medium tabular-nums text-muted-foreground'>
                          #{call.attempt_number}
                        </span>
                        <Badge
                          className={
                            call.outcome === 'resolved'
                              ? 'border-transparent bg-status-success-bg text-status-success-fg'
                              : 'border-transparent bg-status-warning-bg text-status-warning-fg'
                          }
                        >
                          {labelForStatus(call.outcome, locale)}
                        </Badge>
                        <Badge variant='secondary' className='gap-1.5 text-xs'>
                          {isProcessing && <Loader2 className='size-3 animate-spin' />}
                          <span>{friendlyProcessingLabel(call.processing_status, isAr)}</span>
                        </Badge>
                        {call.report?.learned_memory_id && (
                          <Badge variant='outline' className='border-status-success/40 text-status-success-fg'>
                            {call.outcome === 'resolved'
                              ? L('Saved to Solution Guide', 'تم الحفظ في دليل الحلول')
                              : L('Saved Follow-Up Lesson', 'تم حفظ ملاحظة المتابعة')}
                          </Badge>
                        )}
                        {call.duration_seconds > 0 && (
                          <span className='font-mono text-xs tabular-nums text-muted-foreground'>
                            {formatDuration(call.duration_seconds)}
                          </span>
                        )}
                      </div>
                      <span className='text-xs tabular-nums text-muted-foreground'>
                        {formatUtcTimestamp(call.ended_at || call.created_at, locale)}
                      </span>
                    </div>

                    {call.audio_url && (
                      <VoicemailAudioPlayer
                        src={apiUrl(call.audio_url)}
                        initialDurationSeconds={call.duration_seconds}
                      />
                    )}

                    {call.report && (
                      <div className='space-y-1 rounded-lg bg-card p-3 text-xs'>
                        <div className='flex flex-wrap items-center gap-2 font-medium'>
                          <span>{labelForCategory(call.report.problem_category, locale)}</span>
                          <span className='text-muted-foreground'>·</span>
                          <span className='max-w-prose' dir='auto'>{call.report.call_summary}</span>
                        </div>
                        {call.report.next_action && (
                          <p className='text-status-warning-fg' dir='auto'>
                            <strong>{L('Next step:', 'الخطوة القادمة:')}</strong> {call.report.next_action}
                          </p>
                        )}
                      </div>
                    )}

                    {call.diarized_segments && call.diarized_segments.length > 0 ? (
                      <div className='space-y-2 pt-1 text-xs'>
                        {call.diarized_segments.map((seg, idx) => {
                          const isSpec = seg.role === 'specialist'
                          return (
                            <div
                              key={`${call.id}-seg-${idx}`}
                              className={`flex flex-col ${isSpec ? 'items-end' : 'items-start'}`}
                            >
                              <div
                                className={`max-w-[86%] space-y-1 rounded-xl px-3.5 py-2.5 ${
                                  isSpec
                                    ? 'bg-chat-user-bg text-chat-user-fg'
                                    : 'border border-border bg-chat-assistant-bg text-chat-assistant-fg'
                                }`}
                              >
                                <div className='flex items-center justify-between gap-3 text-xs font-medium opacity-80'>
                                  <span>
                                    {isSpec ? L('Specialist', 'الموظف المختص') : L('Customer', 'العميل')}
                                  </span>
                                  <span className='font-mono tabular-nums'>
                                    <bdi dir='ltr'>
                                      {formatTimer(seg.start_s)} - {formatTimer(seg.end_s)}
                                    </bdi>
                                  </span>
                                </div>
                                <p dir='auto' className='text-sm leading-relaxed'>
                                  {seg.text}
                                </p>
                              </div>
                            </div>
                          )
                        })}
                      </div>
                    ) : (
                      call.full_transcript && (
                        <p className='rounded-lg border border-border bg-card p-3 text-xs leading-relaxed' dir='auto'>
                          {call.full_transcript}
                        </p>
                      )
                    )}
                  </div>
                )
              })}
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  )
}
