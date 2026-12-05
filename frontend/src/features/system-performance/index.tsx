import { useCallback, useEffect, useState } from 'react'
import { Link } from '@tanstack/react-router'
import {
  Activity,
  AlertCircle,
  AlertTriangle,
  Award,
  CheckCircle2,
  Clock,
  Gauge,
  RefreshCw,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Main } from '@/components/layout/main'
import { SvrChartTooltip } from '@/components/svr/chart-tooltip'
import { SvrCrosshairChart } from '@/components/svr/crosshair-chart'
import { KpiCard } from '@/components/svr/kpi-card'
import { BucketText, SVR_TAG_BASE, TicketStatusText } from '@/components/svr/status-badges'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useSvr } from '@/context/svr-provider'
import { api, ApiError } from '@/lib/api'
import { labelForCategory } from '@/lib/i18n'
import { formatPct, formatUtcTimestamp } from '@/lib/taxonomy'
import type { SystemPerformanceResponse } from '@/lib/types'

function formatMsShort(ms: number): string {
  if (!Number.isFinite(ms) || ms <= 0) return '0 ms'
  if (ms < 1000) return `${Math.round(ms)} ms`
  return `${(ms / 1000).toFixed(2)}s`
}

function outcomeTag(outcome: string, L: (en: string, ar: string) => string) {
  if (outcome === 'straight_through') {
    return (
      <span className={`${SVR_TAG_BASE} bg-[#00C853]`}>
        <CheckCircle2 className='size-3 shrink-0' />
        {L('Direct Success', 'نجاح مباشر')}
      </span>
    )
  }
  if (outcome === 'corrected') {
    return (
      <span className={`${SVR_TAG_BASE} bg-[#2979FF]`}>
        {L('Supervisor Adjusted', 'تصحيح إشرافي')}
      </span>
    )
  }
  if (outcome === 'needs_review') {
    return (
      <span className={`${SVR_TAG_BASE} bg-[#EF6C00]`}>
        <AlertTriangle className='size-3 shrink-0' />
        {L('Needs Review', 'مراجعة يدوية')}
      </span>
    )
  }
  if (outcome === 'failed') {
    return (
      <span className={`${SVR_TAG_BASE} bg-[#FF1744]`}>
        <AlertCircle className='size-3 shrink-0' />
        {L('Pipeline Error', 'خطأ معالجة')}
      </span>
    )
  }
  return (
    <span className={`${SVR_TAG_BASE} bg-[#0288D1]`}>
      {L('In Pipeline', 'قيد التنفيذ')}
    </span>
  )
}

export function SystemPerformancePage() {
  const { locale, wsVersion } = useSvr()
  const isAr = locale === 'ar'
  const L = (en: string, ar: string) => (isAr ? ar : en)

  const [data, setData] = useState<SystemPerformanceResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api.getSystemPerformance()
      setData(res)
      setError(null)
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : L('Failed to load system performance.', 'تعذر تحميل أداء النظام.'))
    } finally {
      setLoading(false)
    }
  }, [isAr])

  useEffect(() => {
    void load()
  }, [load])

  useEffect(() => {
    if (wsVersion > 0) void load()
  }, [wsVersion, load])

  const successRatePct = data ? Math.round(data.end_to_end_success_rate * 1000) / 10 : 100
  const p95Ms = data?.e2e_latency_ms?.p95 ?? 0
  const slaTargetMs = data?.e2e_latency_ms?.sla_target_ms ?? 30000
  const errorRate = data?.error_rate ?? 0
  const urgent = data?.urgent_metrics

  const computeStations = (data?.stations ?? []).filter((s) =>
    ['intake', 'transcription', 'ai_analysis', 'routing'].includes(s.key)
  )
  const stationChartData = computeStations.map((s) => ({
    key: s.key,
    name: isAr ? s.label_ar : s.label_en,
    p50: Math.round(s.p50_ms),
    p95: Math.round(s.p95_ms),
    samples: s.sample_count,
  }))
  const chartMax = Math.max(500, ...stationChartData.map((r) => Math.max(r.p50, r.p95)))

  return (
    <Main>
      <div className='mb-6 flex flex-wrap items-center justify-between gap-3'>
        <div>
          <h1 className='text-2xl font-bold tracking-tight'>
            {L('System Performance & End-to-End Routing Health', 'أداء النظام وكفاءة مسار التذاكر الشامل')}
          </h1>
          <p className='mt-1 max-w-prose text-sm text-muted-foreground'>
            {L(
              'Organization-wide pipeline metrics tracking end-to-end routing success, station latency, errors, and urgent handling speed.',
              'مؤشرات شاملة تقيس نسبة التوجيه المباشر الناجح من أول مرة، سرعة كل محطة في المسار، حالات الخطأ، وأداء التذاكر العاجلة.'
            )}
          </p>
        </div>
        <Button variant='outline' size='sm' onClick={() => void load()} disabled={loading}>
          <RefreshCw className='size-4' />
          <span>{L('Refresh', 'تحديث')}</span>
        </Button>
      </div>

      {error && (
        <Alert variant='destructive' className='mb-4'>
          <AlertCircle className='size-4' />
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {/* Gold Metric Hero Banner */}
      <Card className='mb-6 border-[#01D6D0]/35'>
        <CardContent className='flex flex-wrap items-center justify-between gap-4 p-5'>
          <div className='space-y-1.5'>
            <div className='flex flex-wrap items-center gap-2'>
              <span className={`${SVR_TAG_BASE} bg-[#01494F] text-[#01D6D0]`}>
                <Award className='size-3 shrink-0' />
                {L('GOLD SYSTEM METRIC', 'المؤشر الرئيسي للنظام')}
              </span>
              <span className={`${SVR_TAG_BASE} bg-[#00C853]`}>
                {L('No Manual Rework Needed', 'توجيه مباشر بدون تدخل يدوي')}
              </span>
            </div>
            <h2 className='text-lg font-semibold text-foreground'>
              {L('Straight-Through End-to-End Success Rate', 'نسبة نجاح التوجيه الذكي الشامل (E2E)')}
            </h2>
            <p className='max-w-2xl text-xs leading-relaxed text-muted-foreground'>
              {L(
                'Share of completed tickets that walked cleanly from intake through AI analysis and landed directly at the right department and specialist without errors or manual correction.',
                'نسبة التذاكر التي عبرت كل مراحل المعالجة والتحليل واستقرت مباشرة في القسم والموظف المناسب بدون أخطاء أو تعديل يدوي.'
              )}
            </p>
          </div>

          <div className='flex items-baseline gap-4'>
            <div className='text-end'>
              <div className='font-mono text-4xl font-extrabold tabular-nums text-foreground' dir='ltr'>
                {successRatePct.toFixed(1)}%
              </div>
              <div className='mt-1 text-xs text-muted-foreground tabular-nums'>
                {data
                  ? L(
                      `${data.straight_through_count} direct of ${data.completed_tickets} completed`,
                      `${data.straight_through_count} مباشر من أصل ${data.completed_tickets} مكتملة`
                    )
                  : '-'}
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Primary KPIs */}
      <div className='mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4'>
        <KpiCard
          title={L('E2E Latency (p95)', 'زمن المعالجة الشامل (p95)')}
          icon={Gauge}
          value={formatMsShort(p95Ms)}
          pill={{
            label:
              p95Ms <= slaTargetMs
                ? L(`Within ${slaTargetMs / 1000}s target`, `ضمن حد ${slaTargetMs / 1000} ث`)
                : L('Above target', 'تجاوز الحد'),
            tone: p95Ms <= slaTargetMs ? 'green' : 'red',
          }}
        >
          {data
            ? L(
                `Median: ${formatMsShort(data.e2e_latency_ms.p50 ?? 0)} · Avg: ${formatMsShort(data.e2e_latency_ms.mean ?? 0)}`,
                `الوسيط: ${formatMsShort(data.e2e_latency_ms.p50 ?? 0)} · المتوسط: ${formatMsShort(data.e2e_latency_ms.mean ?? 0)}`
              )
            : '-'}
        </KpiCard>

        <KpiCard
          title={L('Total Tickets Processed', 'إجمالي التذاكر المعالجة')}
          icon={Activity}
          value={data?.total_tickets ?? 0}
          pill={{
            label: L(`${data?.tickets_last_24h ?? 0} in last 24h`, `${data?.tickets_last_24h ?? 0} آخر 24 ساعة`),
            tone: 'blue',
          }}
        >
          {data
            ? L(
                `${data.resolved_total} resolved · ${data.active_in_pipeline} active now`,
                `${data.resolved_total} محلولة · ${data.active_in_pipeline} قيد التنفيذ الآن`
              )
            : '-'}
        </KpiCard>

        <KpiCard
          title={L('Pipeline Error Rate', 'نسبة أخطاء النظام')}
          icon={AlertCircle}
          value={formatPct(errorRate, 1)}
          pill={{
            label:
              (data?.failed_count ?? 0) === 0
                ? L('Zero errors', 'صفر أخطاء')
                : L(`${data?.failed_count ?? 0} failed`, `${data?.failed_count ?? 0} أخطاء`),
            tone: (data?.failed_count ?? 0) === 0 ? 'green' : 'red',
          }}
        >
          {data
            ? L(
                `Adjusted: ${data.human_corrected_count} · Review: ${data.escalated_review_count}`,
                `تعديل يدوي: ${data.human_corrected_count} · مراجعة: ${data.escalated_review_count}`
              )
            : '-'}
        </KpiCard>

        <KpiCard
          title={L('Urgent Cases Health', 'أداء الحالات الحرجة')}
          icon={Clock}
          value={urgent ? formatPct(urgent.sla_compliance_rate, 0) : '-'}
          pill={{
            label:
              (urgent?.open_count ?? 0) > 0
                ? L(`${urgent?.open_count} open urgent`, `${urgent?.open_count} حرجة مفتوحة`)
                : L('All urgent handled', 'كل الحرجة معالجة'),
            tone: (urgent?.sla_compliance_rate ?? 1) >= 0.8 ? 'green' : 'orange',
          }}
        >
          {urgent
            ? L(
                `${urgent.total} total urgent · Intake p95: ${formatMsShort(urgent.e2e_p95_ms)}`,
                `${urgent.total} إجمالي الحرجة · زمن الدخول p95: ${formatMsShort(urgent.e2e_p95_ms)}`
              )
            : '-'}
        </KpiCard>
      </div>

      {/* Station Latency Breakdown + Per-Station Chart */}
      <div className='mb-6 grid gap-4 lg:grid-cols-12'>
        <Card className='flex flex-col lg:col-span-7'>
          <CardHeader className='pb-3'>
            <CardTitle className='text-base font-semibold'>
              {L('Processing Time by Pipeline Station (ms)', 'زمن المعالجة عبر محطات النظام (مللي ثانية)')}
            </CardTitle>
            <CardDescription>
              {L(
                'Median (p50) vs tail (p95) timing across voicemail ingestion, transcription, analysis, and skill routing',
                'الوقت الوسيط والذيل لكل محطة من لحظة الاستلام حتى التوجيه للموظف المختص'
              )}
            </CardDescription>
          </CardHeader>
          <CardContent className='flex-1 px-3 pb-4 pt-0'>
            {stationChartData.length === 0 ? (
              <p className='px-4 py-12 text-sm text-muted-foreground'>{L('Loading station metrics...', 'جاري التحميل...')}</p>
            ) : (
              <SvrCrosshairChart
                xLabels={stationChartData.map((s) => s.name)}
                yDomain={[0, chartMax]}
                formatY={(v) => formatMsShort(v)}
                className='w-full'
              >
                <ResponsiveContainer width='100%' height={320}>
                  <BarChart
                    data={stationChartData}
                    barGap={6}
                    barCategoryGap='22%'
                    margin={{ top: 22, right: 12, left: 6, bottom: 10 }}
                  >
                    <CartesianGrid stroke='var(--chart-grid)' strokeWidth={1} />
                    <XAxis
                      dataKey='name'
                      stroke='var(--chart-grid)'
                      tick={{ fill: 'var(--chart-axis)', fontSize: 12, fontWeight: 500 }}
                      tickLine={false}
                      axisLine={{ stroke: 'var(--chart-grid)' }}
                      interval={0}
                      height={36}
                    />
                    <YAxis
                      width={52}
                      domain={[0, chartMax]}
                      stroke='var(--chart-grid)'
                      tick={{ fill: 'var(--chart-axis)', fontSize: 11 }}
                      tickLine={false}
                      axisLine={{ stroke: 'var(--chart-grid)' }}
                    />
                    <Tooltip
                      cursor={false}
                      wrapperClassName='svr-tooltip'
                      content={({ active, payload }) => (
                        <SvrChartTooltip
                          active={active}
                          payload={payload}
                          format={(r: unknown) => {
                            const row = r as { name: string; p50: number; p95: number; samples: number }
                            return {
                              title: row.name,
                              value: `${formatMsShort(row.p50)} / ${formatMsShort(row.p95)}`,
                              caption: L(
                                `p50: ${formatMsShort(row.p50)} · p95: ${formatMsShort(row.p95)} (${row.samples} runs)`,
                                `الوسيط: ${formatMsShort(row.p50)} · الحد الأعلى: ${formatMsShort(row.p95)} (${row.samples} حالة)`
                              ),
                            }
                          }}
                        />
                      )}
                    />
                    <Bar
                      dataKey='p50'
                      name={L('Median (p50)', 'الوسيط')}
                      fill='#00BFA5'
                      radius={[4, 4, 0, 0]}
                      maxBarSize={40}
                      isAnimationActive={false}
                    >
                      <LabelList
                        dataKey='p50'
                        position='top'
                        offset={5}
                        formatter={(v: unknown) => (typeof v === 'number' && v > 0 ? `${Math.round(v)}` : '')}
                        fill='var(--chart-axis)'
                        fontSize={11}
                      />
                    </Bar>
                    <Bar
                      dataKey='p95'
                      name={L('Tail (p95)', 'p95')}
                      fill='#2979FF'
                      radius={[4, 4, 0, 0]}
                      maxBarSize={40}
                      isAnimationActive={false}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </SvrCrosshairChart>
            )}
          </CardContent>
        </Card>

        <Card className='lg:col-span-5'>
          <CardHeader className='pb-3'>
            <CardTitle className='text-base font-semibold'>
              {L('All 6 Pipeline Stations Summary', 'ملخص زمن المحطات الست')}
            </CardTitle>
            <CardDescription>
              {L('Average duration spent in every stage from audio arrival to resolution', 'متوسط الوقت المستغرق في كل مرحلة من الاستلام حتى الحل')}
            </CardDescription>
          </CardHeader>
          <CardContent className='space-y-2.5'>
            {(data?.stations ?? []).map((st, idx) => {
              const isWait = st.key === 'callback_wait' || st.key === 'resolution'
              return (
                <div
                  key={st.key}
                  className='flex items-center justify-between gap-3 rounded-lg border border-border bg-card px-3 py-2.5'
                >
                  <div className='min-w-0'>
                    <div className='text-xs font-semibold text-foreground'>
                      {idx + 1}. {isAr ? st.label_ar : st.label_en}
                    </div>
                    <div className='text-[11px] text-muted-foreground tabular-nums'>
                      {st.sample_count} {L('samples', 'حالة مقاسة')}
                    </div>
                  </div>
                  <div className='text-end font-mono text-xs font-bold tabular-nums text-foreground' dir='ltr'>
                    {isWait ? `${st.mean_seconds.toFixed(1)}s avg` : formatMsShort(st.mean_ms)}
                  </div>
                </div>
              )
            })}
          </CardContent>
        </Card>
      </div>

      {/* Recent Tickets End-to-End Trace */}
      <Card>
        <CardHeader>
          <CardTitle className='text-base font-semibold'>
            {L('Recent Tickets End-to-End Trace', 'سجل التذاكر الأخير عبر المسار الكامل')}
          </CardTitle>
          <CardDescription>
            {L(
              'Inspect how recent customer requests progressed through the pipeline and click any ticket to view per-station times.',
              'متابعة مرور أحدث التذاكر عبر مراحل النظام حتى الاستقرار في وجهتها مع إمكانية فتح مسار أي تذكرة.'
            )}
          </CardDescription>
        </CardHeader>
        <CardContent className='space-y-2.5'>
          {!data || data.recent_tickets.length === 0 ? (
            <p className='py-6 text-sm text-muted-foreground'>{L('No ticket traces recorded yet.', 'لا توجد تذاكر مسجلة بعد.')}</p>
          ) : (
            data.recent_tickets.map((row) => (
              <Link
                key={row.ticket_id}
                to='/tickets/$id'
                params={{ id: row.ticket_id }}
                className='flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-card p-3 transition-colors hover:bg-accent/50'
              >
                <div className='flex min-w-0 flex-wrap items-center gap-2'>
                  <span className='font-mono text-xs font-semibold text-foreground'>
                    #{row.ticket_id.slice(0, 6).toUpperCase()}
                  </span>
                  <span className='text-sm font-medium text-foreground'>
                    {labelForCategory(row.category, locale)}
                  </span>
                  <TicketStatusText status={row.status} locale={locale} />
                  <BucketText bucket={row.queue_priority} locale={locale} />
                  {outcomeTag(row.routing_outcome, L)}
                </div>

                <div className='flex flex-wrap items-center gap-3 text-xs text-muted-foreground tabular-nums'>
                  <span>{row.assigned_agent_name || row.department_name || L('Review Desk', 'المراجعة')}</span>
                  <span className='font-mono font-semibold text-foreground' dir='ltr'>
                    {formatMsShort(row.e2e_ms)}
                  </span>
                  <span>{formatUtcTimestamp(row.created_at, locale)}</span>
                </div>
              </Link>
            ))
          )}
        </CardContent>
      </Card>
    </Main>
  )
}
