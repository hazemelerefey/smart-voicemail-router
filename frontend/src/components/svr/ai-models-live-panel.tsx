import { Link } from '@tanstack/react-router'
import {
  Activity,
  AudioWaveform,
  Brain,
  CheckCircle2,
  Clock,
  Cpu,
  Database,
  GitBranch,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Target,
  Users,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { KpiCard } from '@/components/svr/kpi-card'
import { type Locale, labelForCategory } from '@/lib/i18n'
import { formatPct, formatUtcTimestamp } from '@/lib/taxonomy'
import type { ModelsTelemetryResponse } from '@/lib/types'

const LATENCY_TARGET_MS = 30000

interface AiModelsLivePanelProps {
  telemetry: ModelsTelemetryResponse | null
  locale: Locale
  wsConnected?: boolean
  onRefresh?: () => void
}

function fmtMs(ms: number | undefined): string {
  if (ms === undefined || !Number.isFinite(ms) || ms <= 0) return '-'
  return ms >= 1000 ? `${(ms / 1000).toFixed(2)}s` : `${Math.round(ms)}ms`
}

const SOLID_PILL_BASE =
  'inline-flex shrink-0 items-center justify-center rounded-full px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide leading-4 text-white whitespace-nowrap shadow-xs'

const SUB_TAG_BASE =
  'inline-flex shrink-0 items-center justify-center rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide leading-4 text-white whitespace-nowrap shadow-xs'

function StatusPill({ status, label }: { status: string; label?: string }) {
  const s = status.toLowerCase()
  let bg = 'bg-[#616161]'
  if (s === 'online' || s === 'ok' || s === 'verified' || s === 'fast_verified') {
    bg = 'bg-[#00C853]'
  } else if (s === 'corrected' || s === 'adjudicated' || s === 'verify_only') {
    bg = 'bg-[#2979FF]'
  } else if (s === 'low_conf' || s === 'uncertain' || s === 'repaired' || s === 'flagged' || s === 'degraded') {
    bg = 'bg-[#EF6C00]'
  } else if (s === 'failed' || s === 'offline' || s === 'error') {
    bg = 'bg-[#FF1744]'
  }
  return <span className={`${SOLID_PILL_BASE} ${bg}`}>{label ?? status}</span>
}

function urgencyPillBg(val: string | null | undefined): string {
  if (val === 'high') return 'bg-[#FF1744]'
  if (val === 'medium') return 'bg-[#EF6C00]'
  if (val === 'low') return 'bg-[#2979FF]'
  return 'bg-[#616161]'
}

function statePillBg(val: string | null | undefined): string {
  if (val === 'mad') return 'bg-[#FF1744]'
  if (val === 'frustrated') return 'bg-[#EF6C00]'
  if (val === 'calm') return 'bg-[#2979FF]'
  if (val === 'satisfied') return 'bg-[#00C853]'
  return 'bg-[#616161]'
}

function churnPillBg(val: string | null | undefined): string {
  if (val === 'at_risk') return 'bg-[#FF1744]'
  if (val === 'not_at_risk') return 'bg-[#00C853]'
  return 'bg-[#616161]'
}

function gatePillBg(status: string | null | undefined): string {
  const s = (status ?? '').toLowerCase()
  if (s === 'verified' || s === 'ok' || s === 'fast_path' || s === 'analyze_only') return 'bg-[#00C853]'
  if (s === 'corrected') return 'bg-[#2979FF]'
  if (s === 'repaired' || s === 'uncertain') return 'bg-[#EF6C00]'
  if (s === 'failed' || s === 'error') return 'bg-[#FF1744]'
  return 'bg-[#616161]'
}

const HEAD_LABELS: Record<string, { en: string; ar: string }> = {
  complaint_category: { en: 'Category (11-cls)', ar: 'فئة الشكوى' },
  complaint_urgency: { en: 'Urgency (3-cls)', ar: 'الاستعجال' },
  customer_state: { en: 'Customer State (4-cls)', ar: 'حالة العميل' },
  churn_risk: { en: 'Churn Risk (2-cls)', ar: 'خطر الفقد' },
}

export function AiModelsLivePanel({
  telemetry,
  locale,
  wsConnected = false,
  onRefresh,
}: AiModelsLivePanelProps) {
  const isAr = locale === 'ar'
  const L = (en: string, ar: string) => (isAr ? ar : en)

  if (!telemetry) {
    return (
      <Card>
        <CardContent className='flex items-center justify-between py-6 text-sm text-muted-foreground'>
          <span>{L('Loading real-time AI model telemetry...', 'جاري تحميل قياسات النماذج الحية...')}</span>
        </CardContent>
      </Card>
    )
  }

  const { cohere_asr, marbert_v2, voicegate_orchestrator } = telemetry
  const mem = voicegate_orchestrator.memory
  const liveP95 = telemetry.e2e_latency_ms?.p95 ?? 0
  const liveP50 = telemetry.e2e_latency_ms?.p50 ?? 0

  return (
    <div className='space-y-4'>
      {/* Structured Live Telemetry Header */}
      <Card>
        <CardContent className='flex flex-wrap items-center justify-between gap-4 px-5 py-4'>
          <div className='flex items-center gap-3'>
            <div className='flex size-9 shrink-0 items-center justify-center rounded-lg border border-border bg-[var(--chart-canvas)]'>
              <Activity className='size-4 text-muted-foreground' />
            </div>
            <div>
              <div className='flex flex-wrap items-center gap-2.5'>
                <span className='text-sm font-semibold tracking-tight text-foreground'>
                  {L('Live Multi-Model AI Pipeline Telemetry', 'مراقبة منظومة نماذج الذكاء الاصطناعي الحية')}
                </span>
                <span
                  className={`${SOLID_PILL_BASE} ${
                    wsConnected ? 'bg-status-success-bg text-status-success-fg' : 'bg-status-info-bg text-status-info-fg'
                  }`}
                >
                  {wsConnected ? L('Real-time Stream', 'بث مباشر') : L('Live DB', 'متصل')}
                </span>
              </div>
              <p className='mt-0.5 max-w-prose text-xs text-muted-foreground'>
                {L(
                  `Updated ${formatUtcTimestamp(telemetry.generated_at, locale)} · Active WS ${telemetry.active_ws_connections} · Last 3 results per model auto-refresh on every ticket`,
                  `آخر تحديث ${formatUtcTimestamp(telemetry.generated_at, locale)} · تحديث تلقائي لآخر 3 نتائج لكل نموذج مع كل تذكرة`
                )}
              </p>
            </div>
          </div>

          {onRefresh && (
            <Button variant='outline' size='sm' onClick={onRefresh}>
              <RefreshCw className='size-3.5' />
              <span>{L('Sync Telemetry', 'مزامنة القياسات')}</span>
            </Button>
          )}
        </CardContent>
      </Card>

      {/* 4-Column Live Telemetry KPI Grid matching Benchmark KPI Cards */}
      <div className='grid gap-4 sm:grid-cols-2 lg:grid-cols-4'>
        <KpiCard
          title={L('Ready / Total', 'جاهزة / الإجمالي')}
          icon={CheckCircle2}
          value={
            <>
              {telemetry.ready_tickets}
              <span className='mx-1 text-lg font-medium text-muted-foreground'>/</span>
              {telemetry.total_tickets}
            </>
          }
          pill={
            telemetry.total_tickets === 0
              ? { label: L('No tickets', 'لا تذاكر'), tone: 'grey' }
              : telemetry.failed_tickets > 0
                ? { label: L(`${telemetry.failed_tickets} Failed`, `${telemetry.failed_tickets} فشل`), tone: 'red' }
                : { label: L('Pipeline Active', 'المنظومة نشطة'), tone: 'green' }
          }
        >
          {L(
            `${telemetry.unassigned_tickets} unassigned · ${telemetry.failed_tickets} failed`,
            `${telemetry.unassigned_tickets} بدون معين · ${telemetry.failed_tickets} فشل`
          )}
        </KpiCard>

        <KpiCard
          title={L('Escalated Review', 'تصعيد المراجعة')}
          icon={Users}
          value={formatPct(telemetry.escalated_human_review_rate, 1)}
          pill={
            telemetry.total_tickets === 0
              ? { label: L('No data', 'لا بيانات'), tone: 'grey' }
              : telemetry.escalated_human_review_rate <= 0.2
                ? { label: L('Within 20% target', 'ضمن 20%'), tone: 'green' }
                : { label: L('Above 20% target', 'أعلى من 20%'), tone: 'red' }
          }
        >
          {L(
            `${telemetry.escalated_human_review_count} escalated · QA 5%: ${telemetry.qa_sampled_count} / ${telemetry.total_tickets} (${formatPct(telemetry.qa_sample_rate, 1)})`,
            `${telemetry.escalated_human_review_count} تصعيد · عينة 5%: ${telemetry.qa_sampled_count} / ${telemetry.total_tickets} (${formatPct(telemetry.qa_sample_rate, 1)})`
          )}
        </KpiCard>

        <KpiCard
          title={L('Mean Confidence', 'متوسط الثقة')}
          icon={Target}
          value={formatPct(telemetry.avg_confidence, 1)}
          pill={
            telemetry.total_tickets === 0
              ? { label: L('No data', 'لا بيانات'), tone: 'grey' }
              : telemetry.avg_confidence >= 0.5
                ? { label: L('Calibrated', 'معايرة مستقرة'), tone: 'blue' }
                : { label: L('Low Confidence', 'ثقة منخفضة'), tone: 'orange' }
          }
        >
          {L(
            `Below thresh: ${formatPct(marbert_v2.below_threshold_rate, 1)} · ${telemetry.total_tickets} tickets`,
            `أقل من الحد: ${formatPct(marbert_v2.below_threshold_rate, 1)} · ${telemetry.total_tickets} تذكرة`
          )}
        </KpiCard>

        <KpiCard
          title={L('Live E2E p50 / p95', 'الزمن الحي p50 / p95')}
          icon={Clock}
          value={
            liveP50 > 0 || liveP95 > 0 ? (
              <span className='text-2xl' dir='ltr'>
                {fmtMs(liveP50)}
                <span className='mx-1 text-base font-medium text-muted-foreground'>/</span>
                {fmtMs(liveP95)}
              </span>
            ) : (
              '-'
            )
          }
          pill={
            liveP95 <= 0
              ? { label: L('No data', 'لا بيانات'), tone: 'grey' }
              : liveP95 <= LATENCY_TARGET_MS
                ? { label: L('Within 30s SLA', 'ضمن 30 ثانية'), tone: 'green' }
                : { label: L('Above 30s SLA', 'أعلى من 30 ثانية'), tone: 'red' }
          }
        >
          {L(
            `ASR ${fmtMs(cohere_asr.latency_ms.p50)} · MARBERT ${fmtMs(marbert_v2.latency_ms.p50)} · VG ${fmtMs(voicegate_orchestrator.adjudicate_latency_ms.p50)}`,
            `ASR ${fmtMs(cohere_asr.latency_ms.p50)} · MARBERT ${fmtMs(marbert_v2.latency_ms.p50)} · VG ${fmtMs(voicegate_orchestrator.adjudicate_latency_ms.p50)}`
          )}
        </KpiCard>
      </div>

      {/* 3 Advanced Model Subsystem Cards */}
      <div className='grid grid-cols-1 gap-4 xl:grid-cols-3'>
        {/* 1. Cohere Arabic ASR */}
        <Card className='flex flex-col'>
          <CardHeader className='pb-3'>
            <div className='flex items-start justify-between gap-2'>
              <div className='flex items-center gap-2.5'>
                <div className='flex size-8 shrink-0 items-center justify-center rounded-md border border-border bg-[var(--chart-canvas)]'>
                  <AudioWaveform className='size-4 text-muted-foreground' />
                </div>
                <div>
                  <CardTitle className='text-base'>{cohere_asr.name}</CardTitle>
                  <CardDescription className='font-mono text-xs'>{cohere_asr.model_id}</CardDescription>
                </div>
              </div>
              <StatusPill status={cohere_asr.status} label={`${cohere_asr.device.toUpperCase()} · INT8`} />
            </div>
          </CardHeader>
          <CardContent className='flex flex-1 flex-col justify-between gap-4'>
            <div className='grid grid-cols-2 gap-2 text-xs'>
              <div className='rounded-md border border-border bg-[var(--chart-canvas)] p-2.5'>
                <div className='text-muted-foreground'>{L('Runs / Success', 'التشغيل / النجاح')}</div>
                <div className='mt-0.5 font-mono text-sm font-bold text-foreground tabular-nums'>
                  {cohere_asr.total_runs} · {formatPct(cohere_asr.success_rate, 1)}
                </div>
              </div>
              <div className='rounded-md border border-border bg-[var(--chart-canvas)] p-2.5'>
                <div className='text-muted-foreground'>{L('Latency p50 / p95', 'الزمن p50 / p95')}</div>
                <div className='mt-0.5 font-mono text-sm font-bold text-foreground tabular-nums' dir='ltr'>
                  {fmtMs(cohere_asr.latency_ms.p50)} / {fmtMs(cohere_asr.latency_ms.p95)}
                </div>
              </div>
              <div className='rounded-md border border-border bg-[var(--chart-canvas)] p-2.5'>
                <div className='text-muted-foreground'>{L('Avg Logprob', 'متوسط Logprob')}</div>
                <div className='mt-0.5 font-mono text-sm font-bold text-foreground tabular-nums' dir='ltr'>
                  {cohere_asr.avg_logprob !== null && cohere_asr.avg_logprob !== undefined
                    ? cohere_asr.avg_logprob.toFixed(3)
                    : '-'}
                </div>
              </div>
              <div className='rounded-md border border-border bg-[var(--chart-canvas)] p-2.5'>
                <div className='text-muted-foreground'>{L('Avg Silence / Flagged', 'الصمت / التنبيه')}</div>
                <div className='mt-0.5 font-mono text-sm font-bold text-foreground tabular-nums' dir='ltr'>
                  {cohere_asr.avg_no_speech_prob !== null && cohere_asr.avg_no_speech_prob !== undefined
                    ? cohere_asr.avg_no_speech_prob.toFixed(2)
                    : '-'}{' '}
                  · {formatPct(cohere_asr.flagged_rate, 1)}
                </div>
              </div>
            </div>

            <div className='space-y-2'>
              <div className='flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-muted-foreground'>
                <span>{L('Last 3 Transcriptions', 'آخر 3 تفريغات صوتية')}</span>
                <span className='font-mono text-foreground'>{cohere_asr.backend}</span>
              </div>
              {cohere_asr.recent_results.length === 0 ? (
                <p className='rounded-md border border-dashed border-border bg-[var(--chart-canvas)] p-3 text-xs text-muted-foreground'>
                  {L('No transcriptions yet.', 'لا توجد تفريغات بعد.')}
                </p>
              ) : (
                <div className='space-y-2'>
                  {cohere_asr.recent_results.map((item) => (
                    <Link
                      key={item.ticket_id}
                      to='/tickets/$id'
                      params={{ id: item.ticket_id }}
                      className='block rounded-md border border-border bg-[var(--chart-canvas)] p-2.5 transition-colors motion-reduce:transition-none hover:border-ring'
                    >
                      <div className='flex items-center justify-between gap-2 text-xs'>
                        <span className='truncate font-mono font-semibold text-foreground'>{item.file_name}</span>
                        <div className='flex shrink-0 items-center gap-1.5'>
                          <StatusPill status={item.status} />
                          <span className='font-mono font-semibold text-foreground tabular-nums'>
                            {fmtMs(item.latency_ms)}
                          </span>
                        </div>
                      </div>
                      <p className='mt-1 line-clamp-2 text-xs text-foreground/90' dir='auto'>
                        {item.transcript_preview || '-'}
                      </p>
                      <div className='mt-1.5 flex items-center justify-between text-xs text-muted-foreground tabular-nums'>
                        <span dir='ltr'>
                          logprob: {item.min_avg_logprob !== null && item.min_avg_logprob !== undefined ? item.min_avg_logprob.toFixed(3) : '-'} · nsp:{' '}
                          {item.max_no_speech_prob !== null && item.max_no_speech_prob !== undefined ? item.max_no_speech_prob.toFixed(2) : '-'}
                        </span>
                        <span className='font-mono'>#{item.ticket_id.slice(0, 8)}</span>
                      </div>
                    </Link>
                  ))}
                </div>
              )}
            </div>
          </CardContent>
        </Card>

        {/* 2. MARBERTv2 4-Head Classifier */}
        <Card className='flex flex-col'>
          <CardHeader className='pb-3'>
            <div className='flex items-start justify-between gap-2'>
              <div className='flex items-center gap-2.5'>
                <div className='flex size-8 shrink-0 items-center justify-center rounded-md border border-border bg-[var(--chart-canvas)]'>
                  <Cpu className='size-4 text-muted-foreground' />
                </div>
                <div>
                  <CardTitle className='text-base'>{marbert_v2.name}</CardTitle>
                  <CardDescription className='font-mono text-xs'>{marbert_v2.model_id}</CardDescription>
                </div>
              </div>
              <StatusPill status={marbert_v2.status} label={marbert_v2.backend.toUpperCase()} />
            </div>
          </CardHeader>
          <CardContent className='flex flex-1 flex-col justify-between gap-4'>
            <div className='space-y-3'>
              <div className='grid grid-cols-3 gap-2 text-xs'>
                <div className='rounded-md border border-border bg-[var(--chart-canvas)] p-2'>
                  <div className='text-muted-foreground'>{L('Runs', 'التشغيل')}</div>
                  <div className='mt-0.5 font-mono text-sm font-bold text-foreground tabular-nums'>{marbert_v2.total_runs}</div>
                </div>
                <div className='rounded-md border border-border bg-[var(--chart-canvas)] p-2'>
                  <div className='text-muted-foreground'>{L('Avg Conf', 'متوسط الثقة')}</div>
                  <div className='mt-0.5 font-mono text-sm font-bold text-foreground tabular-nums'>
                    {formatPct(marbert_v2.avg_confidence, 1)}
                  </div>
                </div>
                <div className='rounded-md border border-border bg-[var(--chart-canvas)] p-2'>
                  <div className='text-muted-foreground'>{L('p50 / p95', 'p50 / p95')}</div>
                  <div className='mt-0.5 font-mono text-xs font-bold text-foreground tabular-nums' dir='ltr'>
                    {fmtMs(marbert_v2.latency_ms.p50)} / {fmtMs(marbert_v2.latency_ms.p95)}
                  </div>
                </div>
              </div>

              <div className='space-y-2 rounded-md border border-border bg-[var(--chart-canvas)] p-2.5'>
                <div className='text-xs font-medium text-muted-foreground'>
                  {L('Per-Head Mean Confidence', 'متوسط ثقة كل نموذج فرعي')}
                </div>
                {(['complaint_category', 'complaint_urgency', 'customer_state', 'churn_risk'] as const).map((field) => {
                  const val = marbert_v2.per_head_avg_confidence[field] ?? 0
                  return (
                    <div key={field} className='space-y-1'>
                      <div className='flex items-center justify-between text-xs'>
                        <span className='text-foreground'>{HEAD_LABELS[field][locale]}</span>
                        <span className='font-mono font-semibold text-foreground tabular-nums'>{formatPct(val, 1)}</span>
                      </div>
                      <div className='h-1.5 w-full overflow-hidden rounded-full bg-border'>
                        <div
                          className='h-full rounded-full bg-status-info'
                          style={{ width: `${Math.min(100, Math.round(val * 100))}%` }}
                        />
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>

            <div className='space-y-2'>
              <div className='flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-muted-foreground'>
                <span>{L('Last 3 Classifications', 'آخر 3 تصنيفات')}</span>
                <span className='font-mono text-foreground'>
                  {L('Below thresh', 'أقل من الحد')}: {formatPct(marbert_v2.below_threshold_rate, 1)}
                </span>
              </div>
              {marbert_v2.recent_results.length === 0 ? (
                <p className='rounded-md border border-dashed border-border bg-[var(--chart-canvas)] p-3 text-xs text-muted-foreground'>
                  {L('No classifications yet.', 'لا توجد تصنيفات بعد.')}
                </p>
              ) : (
                <div className='space-y-2'>
                  {marbert_v2.recent_results.map((item) => (
                    <Link
                      key={item.ticket_id}
                      to='/tickets/$id'
                      params={{ id: item.ticket_id }}
                      className='block rounded-md border border-border bg-[var(--chart-canvas)] p-2.5 transition-colors motion-reduce:transition-none hover:border-ring'
                    >
                      <div className='flex items-center justify-between gap-2 text-xs'>
                        <span className='truncate font-semibold text-foreground'>
                          {labelForCategory(item.complaint_category, locale)}
                        </span>
                        <div className='flex shrink-0 items-center gap-1.5'>
                          <span className='font-mono font-bold text-foreground tabular-nums'>
                            {formatPct(item.confidence, 1)}
                          </span>
                          <span className='font-mono text-muted-foreground tabular-nums'>
                            {fmtMs(item.latency_ms)}
                          </span>
                        </div>
                      </div>
                      <div className='mt-2 flex flex-wrap items-center gap-1.5 text-xs'>
                        <span className={`${SUB_TAG_BASE} ${urgencyPillBg(item.complaint_urgency)}`}>
                          {item.complaint_urgency ?? '-'}
                        </span>
                        <span className={`${SUB_TAG_BASE} ${statePillBg(item.customer_state)}`}>
                          {item.customer_state ?? '-'}
                        </span>
                        <span className={`${SUB_TAG_BASE} ${churnPillBg(item.churn_risk)}`}>
                          {item.churn_risk ?? '-'}
                        </span>
                        <span className='ms-auto font-mono text-muted-foreground'>
                          {item.file_name} · #{item.ticket_id.slice(0, 8)}
                        </span>
                      </div>
                    </Link>
                  ))}
                </div>
              )}
            </div>
          </CardContent>
        </Card>

        {/* 3. VoiceGate Cognitive Orchestrator */}
        <Card className='flex flex-col'>
          <CardHeader className='pb-3'>
            <div className='flex items-start justify-between gap-2'>
              <div className='flex items-center gap-2.5'>
                <div className='flex size-8 shrink-0 items-center justify-center rounded-md border border-border bg-[var(--chart-canvas)]'>
                  <Brain className='size-4 text-muted-foreground' />
                </div>
                <div>
                  <CardTitle className='text-base'>{voicegate_orchestrator.name}</CardTitle>
                  <CardDescription className='font-mono text-xs'>
                    {voicegate_orchestrator.model_id} + {voicegate_orchestrator.embed_model}
                  </CardDescription>
                </div>
              </div>
              <StatusPill status={voicegate_orchestrator.status} label='LANGGRAPH · 4-MEM' />
            </div>
          </CardHeader>
          <CardContent className='flex flex-1 flex-col justify-between gap-4'>
            <div className='space-y-3'>
              <div className='grid grid-cols-3 gap-2 text-xs'>
                <div className='rounded-md border border-border bg-[var(--chart-canvas)] p-2'>
                  <div className='text-muted-foreground'>{L('Fast / Adj', 'سريع / تدقيق')}</div>
                  <div className='mt-0.5 font-mono text-sm font-bold text-foreground tabular-nums'>
                    {voicegate_orchestrator.fast_verified_count} / {voicegate_orchestrator.adjudicated_count}
                  </div>
                </div>
                <div className='rounded-md border border-border bg-[var(--chart-canvas)] p-2'>
                  <div className='text-muted-foreground'>{L('Agree / Fix', 'تطابق / تصحيح')}</div>
                  <div className='mt-0.5 font-mono text-sm font-bold text-foreground tabular-nums'>
                    {formatPct(voicegate_orchestrator.agreement_rate, 0)} · {voicegate_orchestrator.override_count}
                  </div>
                </div>
                <div className='rounded-md border border-border bg-[var(--chart-canvas)] p-2'>
                  <div className='text-muted-foreground'>{L('Adj p50', 'زمن التحكيم')}</div>
                  <div className='mt-0.5 font-mono text-sm font-bold text-foreground tabular-nums' dir='ltr'>
                    {fmtMs(voicegate_orchestrator.adjudicate_latency_ms.p50)}
                  </div>
                </div>
              </div>

              <div className='grid grid-cols-4 gap-1.5 rounded-md border border-border bg-[var(--chart-canvas)] p-2 text-center text-xs'>
                <div>
                  <div className='flex items-center justify-center gap-1 text-muted-foreground'>
                    <Database className='size-3' /> Ep
                  </div>
                  <div className='font-mono font-bold text-foreground tabular-nums'>{mem.episodic_total}</div>
                </div>
                <div>
                  <div className='flex items-center justify-center gap-1 text-muted-foreground'>
                    <GitBranch className='size-3' /> Sem
                  </div>
                  <div className='font-mono font-bold text-foreground tabular-nums'>{mem.semantic_entries_count}</div>
                </div>
                <div>
                  <div className='flex items-center justify-center gap-1 text-muted-foreground'>
                    <Sparkles className='size-3' /> Proc
                  </div>
                  <div className='font-mono font-bold text-foreground tabular-nums'>{mem.procedural_rules_active_count}</div>
                </div>
                <div>
                  <div className='flex items-center justify-center gap-1 text-muted-foreground'>
                    <ShieldCheck className='size-3' /> Train
                  </div>
                  <div className='font-mono font-bold text-foreground tabular-nums'>{mem.training_feedback_total}</div>
                </div>
              </div>
            </div>

            <div className='space-y-2'>
              <div className='flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-muted-foreground'>
                <span>{L('Last 3 Orchestrator Decisions', 'آخر 3 قرارات للمنسق الذكي')}</span>
                <span className='font-mono text-foreground'>
                  {L('Repaired', 'مصلح')}: {voicegate_orchestrator.repaired_count}
                </span>
              </div>
              {voicegate_orchestrator.recent_results.length === 0 ? (
                <p className='rounded-md border border-dashed border-border bg-[var(--chart-canvas)] p-3 text-xs text-muted-foreground'>
                  {L('No orchestrator decisions yet.', 'لا توجد قرارات بعد.')}
                </p>
              ) : (
                <div className='space-y-2'>
                  {voicegate_orchestrator.recent_results.map((item) => (
                    <Link
                      key={item.ticket_id}
                      to='/tickets/$id'
                      params={{ id: item.ticket_id }}
                      className='block rounded-md border border-border bg-[var(--chart-canvas)] p-2.5 transition-colors motion-reduce:transition-none hover:border-ring'
                    >
                      <div className='flex items-center justify-between gap-2 text-xs'>
                        <div className='flex items-center gap-1.5'>
                          <StatusPill status={item.adjudicator_mode} />
                          <span className={`${SUB_TAG_BASE} ${gatePillBg(item.gate_status)}`}>
                            gate:{item.gate_status}
                          </span>
                        </div>
                        <span className='font-mono font-semibold text-foreground tabular-nums'>
                          {fmtMs(item.latency_ms)}
                        </span>
                      </div>
                      <p className='mt-1.5 truncate text-xs text-foreground/90'>
                        {item.assigned_agent_name ?? L('Unassigned', 'غير معين')} ·{' '}
                        {item.memory_episodes_used} {L('ep', 'تجربة')} (sim{' '}
                        {item.max_episode_similarity.toFixed(2)}) · {formatPct(item.calibrated_confidence, 1)}
                      </p>
                      <div className='mt-1 flex items-center justify-between gap-2 text-xs text-muted-foreground'>
                        <span className='truncate'>
                          {item.changed_fields.length > 0
                            ? `${L('Adjusted', 'عدل')}: ${item.changed_fields.join(', ')}`
                            : item.reasoning_preview || L('Verified aligned', 'تحقق متطابق')}
                        </span>
                        <span className='shrink-0 font-mono'>#{item.ticket_id.slice(0, 8)}</span>
                      </div>
                    </Link>
                  ))}
                </div>
              )}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
