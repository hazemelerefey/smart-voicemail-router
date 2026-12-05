import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from '@tanstack/react-router'
import {
  Activity,
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  Award,
  CheckCircle2,
  Clock,
  Mic,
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
import { useSvr } from '@/context/svr-provider'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Main } from '@/components/layout/main'
import { SvrChartTooltip } from '@/components/svr/chart-tooltip'
import { SvrCrosshairChart } from '@/components/svr/crosshair-chart'
import { KpiCard } from '@/components/svr/kpi-card'
import { VoicemailIntakeSheet } from '@/components/svr/voicemail-intake-sheet'
import { api, ApiError } from '@/lib/api'
import { UI_COPY } from '@/lib/i18n'
import { formatPct } from '@/lib/taxonomy'
import type { WorkforceOverviewResponse } from '@/lib/types'

export function OverviewPage() {
  const navigate = useNavigate()
  const { user, locale, wsVersion } = useSvr()
  const t = UI_COPY[locale]
  const isAr = locale === 'ar'
  const L = (en: string, ar: string) => (isAr ? ar : en)

  const [workforce, setWorkforce] = useState<WorkforceOverviewResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [intakeOpen, setIntakeOpen] = useState(false)

  const load = useCallback(async () => {
    setError(null)
    try {
      const wf = await api.listDepartments()
      setWorkforce(wf)
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : L('Failed to load overview.', 'تعذر تحميل النظرة العامة.'))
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

  const isSupervisor = user?.role === 'supervisor'
  const depts = workforce?.departments ?? []
  const ownDept = isSupervisor ? depts[0] ?? null : null

  const rankedDepts = [...depts].sort(
    (a, b) => (b.performance_score ?? Math.round((b.avg_performance_score ?? b.sla_compliance_rate * 100))) -
      (a.performance_score ?? Math.round((a.avg_performance_score ?? a.sla_compliance_rate * 100)))
  )

  const rankedEmployees = ownDept
    ? [...ownDept.employees].sort(
        (a, b) => (b.performance_score ?? 0) - (a.performance_score ?? 0) || b.resolved_today - a.resolved_today
      )
    : []

  const avgOnTimeRate =
    depts.length > 0
      ? depts.reduce((acc, d) => acc + d.sla_compliance_rate, 0) / depts.length
      : 1.0

  type WorkloadRow = {
    name: string
    fullName: string
    slug?: string
    agentId?: string
    assigned: number
    resolved: number
    overdue: number
    score?: number
  }

  const deptChartData: WorkloadRow[] = depts.map((d) => ({
    slug: d.slug,
    name: isAr ? d.name_ar : d.name_en,
    fullName: isAr ? d.name_ar : d.name_en,
    assigned: d.assigned_today,
    resolved: d.resolved_today,
    overdue: d.overdue_count,
    score: d.performance_score ?? Math.round(d.avg_performance_score ?? d.sla_compliance_rate * 100),
  }))

  const empChartData: WorkloadRow[] = (ownDept?.employees ?? []).map((e) => ({
    agentId: e.agent_id,
    name: e.name.split(' ').slice(0, 2).join(' '),
    fullName: e.name,
    assigned: e.assigned_today,
    resolved: e.resolved_today,
    overdue: e.overdue_open_count,
  }))

  const chartSource: WorkloadRow[] = isSupervisor ? empChartData : deptChartData
  const chartYMax = Math.max(4, ...chartSource.map((d) => Math.max(d.assigned, d.resolved)))

  const totalAssignedToday = workforce?.total_assigned_today ?? 0
  const totalResolvedToday = workforce?.total_resolved_today ?? 0
  const totalOverdueOpen = workforce?.total_overdue_open ?? 0
  const totalOpenCases = workforce?.total_open_tickets ?? 0

  return (
    <Main>
      <div className='mb-6 flex flex-wrap items-center justify-between gap-3'>
        <div>
          <h1 className='text-2xl font-semibold tracking-tight'>
            {isSupervisor
              ? L('Department Operations Overview', 'نظرة عامة على أداء القسم')
              : L('Departments & Supervisors Overview', 'نظرة عامة على الأقسام والمشرفين')}
          </h1>
          <p className='mt-1 max-w-prose text-sm text-muted-foreground'>
            {isSupervisor
              ? L(
                  'Daily team responsiveness, resolved cases, and employee performance rankings.',
                  'متابعة سرعة استجابة فريقك اليوم، الحالات المحلولة، وترتيب أداء الموظفين.'
                )
              : L(
                  'Daily summary across telecom departments and supervisors. Open All Departments for detailed scorecards.',
                  'ملخص يومي لأداء الأقسام والمشرفين. افتح كل الأقسام لعرض التفاصيل الكاملة لكل فريق.'
                )}
          </p>
        </div>
        <div className='flex items-center gap-2'>
          <Button variant='outline' size='sm' onClick={() => void load()} disabled={loading}>
            <RefreshCw className='size-4' />
            <span>{L('Refresh', 'تحديث')}</span>
          </Button>
          {!isSupervisor && (
            <Button size='sm' onClick={() => setIntakeOpen(true)}>
              <Mic className='size-4' />
              <span>{t.intakeOpen}</span>
            </Button>
          )}
        </div>
      </div>

      {error && (
        <Alert variant='destructive' className='mb-4'>
          <AlertCircle className='size-4' />
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {/* 4 Daily KPI Cards */}
      <div className='mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4'>
        <KpiCard
          title={isSupervisor ? L('Team Cases Today', 'حالات الفريق اليوم') : L('Active Cases Today', 'حالات اليوم')}
          icon={Activity}
          value={totalAssignedToday}
          pill={{
            label: isSupervisor
              ? L(`${ownDept?.employee_count ?? 5} specialists`, `${ownDept?.employee_count ?? 5} موظفين`)
              : L(`${workforce?.department_count ?? 4} departments`, `${workforce?.department_count ?? 4} أقسام`),
            tone: 'blue',
          }}
        >
          {L(`${totalOpenCases} open callbacks in queue`, `${totalOpenCases} مكالمة مفتوحة حاليا`)}
        </KpiCard>

        <KpiCard
          title={L('On-Time Callback Rate', 'نسبة الالتزام بالوقت')}
          icon={Clock}
          value={formatPct(avgOnTimeRate, 0)}
          pill={{
            label: avgOnTimeRate >= 0.8 ? L('Healthy', 'ممتاز') : L('Needs focus', 'يحتاج متابعة'),
            tone: avgOnTimeRate >= 0.8 ? 'green' : 'orange',
          }}
        >
          {L('Callbacks answered within target window', 'الرد على العملاء ضمن المهلة المحددة')}
        </KpiCard>

        <KpiCard
          title={L('Resolved Today', 'المحلولة اليوم')}
          icon={CheckCircle2}
          value={totalResolvedToday}
          pill={{
            label: totalResolvedToday > 0 ? L('Completed', 'منجزة') : L('Today', 'اليوم'),
            tone: 'green',
          }}
        >
          {L('Customer cases closed with outcome', 'شكاوى تم حلها وإغلاقها اليوم')}
        </KpiCard>

        <KpiCard
          title={L('Overdue Cases', 'حالات متأخرة')}
          icon={AlertTriangle}
          value={totalOverdueOpen}
          pill={{
            label: totalOverdueOpen === 0 ? L('All on time', 'لا يوجد تأخير') : L('Requires escalation', 'تحتاج متابعة'),
            tone: totalOverdueOpen === 0 ? 'green' : 'red',
          }}
        >
          {isSupervisor
            ? L('Open cases past callback deadline', 'حالات مفتوحة تجاوزت وقت الاستجابة')
            : L('Total overdue cases across departments', 'إجمالي الحالات المتأخرة عبر الأقسام')}
        </KpiCard>
      </div>

      {/* Main Asymmetric Grid (7 / 5) */}
      <div className='grid grid-cols-1 gap-4 lg:grid-cols-12'>
        {/* Primary Chart */}
        <Card className='flex flex-col lg:col-span-7'>
          <CardHeader className='pb-3'>
            <CardTitle className='text-base font-medium'>
              {isSupervisor
                ? L('Team Daily Resolution Progress', 'إنجاز الموظفين اليوم')
                : L('Department Workload Today', 'حجم العمل والإنجاز عبر الأقسام اليوم')}
            </CardTitle>
            <CardDescription>
              {isSupervisor
                ? L('Cases assigned today vs resolved today across your specialists', 'الحالات المسندة مقابل المحلولة لكل موظف في فريقك')
                : L('Cases assigned today vs resolved today across all departments', 'مقارنة الحالات الجديدة بالمحلولة اليوم في كل قسم')}
            </CardDescription>
          </CardHeader>
          <CardContent className='flex flex-1 flex-col px-3 pb-4 pt-0'>
            {chartSource.length === 0 ? (
              <p className='px-4 py-12 text-sm text-muted-foreground'>{t.loading}</p>
            ) : (
              <SvrCrosshairChart
                xLabels={chartSource.map((d) => d.name)}
                yDomain={[0, chartYMax]}
                formatY={(v) => String(Math.round(v))}
                className='w-full'
              >
                <ResponsiveContainer width='100%' height={360}>
                  <BarChart
                    data={chartSource}
                    barGap={6}
                    barCategoryGap='20%'
                    margin={{ top: 22, right: 12, left: 4, bottom: 10 }}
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
                      width={34}
                      domain={[0, chartYMax]}
                      stroke='var(--chart-grid)'
                      tick={{ fill: 'var(--chart-axis)', fontSize: 12 }}
                      tickLine={false}
                      axisLine={{ stroke: 'var(--chart-grid)' }}
                      allowDecimals={false}
                    />
                    <Tooltip
                      cursor={false}
                      wrapperClassName='svr-tooltip'
                      content={({ active, payload }) => (
                        <SvrChartTooltip
                          active={active}
                          payload={payload}
                          format={(r) => {
                            const row = r as { name: string; fullName?: string; assigned: number; resolved: number; overdue: number }
                            return {
                              title: row.fullName || row.name,
                              value: `${row.assigned} / ${row.resolved}`,
                              caption: L(
                                `${row.assigned} assigned · ${row.resolved} resolved · ${row.overdue} overdue`,
                                `${row.assigned} مسندة · ${row.resolved} محلولة · ${row.overdue} متأخرة`
                              ),
                            }
                          }}
                        />
                      )}
                    />
                    <Bar
                      dataKey='assigned'
                      name={L('Assigned', 'المسندة')}
                      fill='var(--chart-bar-fill)'
                      radius={[4, 4, 0, 0]}
                      maxBarSize={42}
                      isAnimationActive={false}
                      onClick={(entry) => {
                        const row = (entry as unknown as { payload?: WorkloadRow })?.payload
                        if (!isSupervisor && row?.slug) {
                          void navigate({ to: '/departments/$slug', params: { slug: row.slug } })
                        } else if (isSupervisor && row?.agentId) {
                          void navigate({ to: '/employees/$id', params: { id: row.agentId } })
                        }
                      }}
                    >
                      <LabelList
                        dataKey='assigned'
                        position='top'
                        offset={6}
                        formatter={(v: unknown) => (typeof v === 'number' && v > 0 ? String(v) : '')}
                        fill='var(--chart-axis)'
                        fontSize={12}
                        fontWeight={500}
                      />
                    </Bar>
                    <Bar
                      dataKey='resolved'
                      name={L('Resolved', 'المحلولة')}
                      fill='var(--brand-accent)'
                      radius={[4, 4, 0, 0]}
                      maxBarSize={42}
                      isAnimationActive={false}
                    >
                      <LabelList
                        dataKey='resolved'
                        position='top'
                        offset={6}
                        formatter={(v: unknown) => (typeof v === 'number' && v > 0 ? String(v) : '')}
                        fill='var(--chart-axis)'
                        fontSize={12}
                        fontWeight={500}
                      />
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </SvrCrosshairChart>
            )}
          </CardContent>
        </Card>

        {/* Ranked Leaderboard: Top Departments (Admin) OR Top Specialists (Supervisor) */}
        <Card className='lg:col-span-5'>
          <CardHeader className='flex flex-row items-center justify-between gap-2 pb-3'>
            <div>
              <CardTitle className='flex items-center gap-2 text-base font-medium'>
                <Award className='size-4 text-muted-foreground' />
                {isSupervisor
                  ? L('Top Specialists (0-100%)', 'أفضل الموظفين في القسم (0-100%)')
                  : L('Top Departments (0-100%)', 'ترتيب الأقسام حسب الأداء (0-100%)')}
              </CardTitle>
              <CardDescription>
                {isSupervisor
                  ? L('Click any specialist to open their rating scorecard', 'اضغط على أي موظف لفتح بطاقة تقييمه الكاملة')
                  : L('Ranked by response speed, on-time SLA, and resolution rate', 'الترتيب حسب سرعة الاستجابة والالتزام بالمهلة ونسبة الحل')}
              </CardDescription>
            </div>
            <Button variant='ghost' size='sm' asChild>
              <Link to='/departments'>
                {isSupervisor ? L('Full Team', 'الفريق') : L('All Departments', 'كل الأقسام')}
                <ArrowRight className='ms-1 size-4 rtl:rotate-180' />
              </Link>
            </Button>
          </CardHeader>

          <CardContent className='space-y-3'>
            {!isSupervisor ? (
              rankedDepts.length === 0 ? (
                <p className='text-sm text-muted-foreground'>{t.loading}</p>
              ) : (
                rankedDepts.map((dept, idx) => {
                  const score =
                    dept.performance_score ??
                    Math.round(dept.avg_performance_score ?? dept.sla_compliance_rate * 100)
                  return (
                    <Link
                      key={dept.department_id}
                      to='/departments/$slug'
                      params={{ slug: dept.slug }}
                      className='block space-y-2 rounded-lg border border-border bg-surface-1 p-3.5 transition-colors motion-reduce:transition-none hover:bg-surface-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring'
                    >
                      <div className='flex items-center justify-between gap-3'>
                        <div className='flex min-w-0 items-center gap-2.5'>
                          <span className='inline-flex size-6 shrink-0 items-center justify-center rounded-md bg-surface-interactive font-mono text-xs font-medium tabular-nums text-foreground'>
                            {idx + 1}
                          </span>
                          <div className='min-w-0'>
                            <p className='truncate text-sm font-medium text-foreground'>
                              {isAr ? dept.name_ar : dept.name_en}
                            </p>
                            <p className='truncate text-xs text-muted-foreground'>
                              {dept.supervisor_name
                                ? `${L('Supervisor:', 'المشرف:')} ${dept.supervisor_name}`
                                : `${dept.employee_count} ${L('specialists', 'موظف')}`}
                            </p>
                          </div>
                        </div>
                        <span className='font-mono text-base font-semibold tabular-nums text-foreground'>
                          {score}%
                        </span>
                      </div>
                      <div className='h-1.5 w-full overflow-hidden rounded-full bg-secondary'>
                        <div
                          className='h-full rounded-full bg-[#00BFA5]'
                          style={{ width: `${Math.max(4, Math.min(100, score))}%` }}
                        />
                      </div>
                      <div className='flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground tabular-nums'>
                        <span>
                          {L(`${dept.assigned_today} today · ${dept.resolved_today} solved`, `${dept.assigned_today} اليوم · ${dept.resolved_today} محلولة`)}
                        </span>
                        <span className={dept.overdue_count > 0 ? 'svr-tag rounded-md bg-[#FF1744] px-2 py-0.5 text-[11px] font-semibold text-white' : 'svr-tag rounded-md bg-[#00C853] px-2 py-0.5 text-[11px] font-semibold text-white'}>
                          {dept.overdue_count > 0
                            ? L(`${dept.overdue_count} overdue`, `${dept.overdue_count} متأخرة`)
                            : L('0 overdue', 'لا يوجد تأخير')}
                        </span>
                      </div>
                    </Link>
                  )
                })
              )
            ) : rankedEmployees.length === 0 ? (
              <p className='text-sm text-muted-foreground'>{t.loading}</p>
            ) : (
              rankedEmployees.map((emp, idx) => {
                const score = Math.round(emp.performance_score ?? emp.sla_compliance_rate * 100)
                return (
                  <Link
                    key={emp.agent_id}
                    to='/employees/$id'
                    params={{ id: emp.agent_id }}
                    className='block space-y-2 rounded-lg border border-border bg-surface-1 p-3.5 transition-colors motion-reduce:transition-none hover:bg-surface-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring'
                  >
                    <div className='flex items-center justify-between gap-3'>
                      <div className='flex min-w-0 items-center gap-2.5'>
                        <span className='inline-flex size-6 shrink-0 items-center justify-center rounded-md bg-surface-interactive font-mono text-xs font-medium tabular-nums text-foreground'>
                          {idx + 1}
                        </span>
                        <div className='min-w-0'>
                          <p className='truncate text-sm font-medium text-foreground'>{emp.name}</p>
                          <p className='truncate text-xs text-muted-foreground'>
                            {emp.employee_code || emp.job_title}
                          </p>
                        </div>
                      </div>
                      <span className='font-mono text-base font-semibold tabular-nums text-foreground'>
                        {score}%
                      </span>
                    </div>
                    <div className='h-1.5 w-full overflow-hidden rounded-full bg-secondary'>
                      <div
                        className='h-full rounded-full bg-[#00BFA5]'
                        style={{ width: `${Math.max(4, Math.min(100, score))}%` }}
                      />
                    </div>
                    <div className='flex items-center justify-between text-xs text-muted-foreground tabular-nums'>
                      <span>
                        {L(`${emp.assigned_today} assigned · ${emp.resolved_today} solved`, `${emp.assigned_today} مسندة · ${emp.resolved_today} محلولة`)}
                      </span>
                      <span className={emp.overdue_open_count > 0 ? 'svr-tag rounded-md bg-[#FF1744] px-2 py-0.5 text-[11px] font-semibold text-white' : 'svr-tag rounded-md bg-[#00C853] px-2 py-0.5 text-[11px] font-semibold text-white'}>
                        {emp.overdue_open_count > 0
                          ? L(`${emp.overdue_open_count} overdue`, `${emp.overdue_open_count} متأخرة`)
                          : L('On track', 'منتظم')}
                      </span>
                    </div>
                  </Link>
                )
              })
            )}
          </CardContent>
        </Card>
      </div>

      {!isSupervisor && (
        <VoicemailIntakeSheet
          open={intakeOpen}
          locale={locale}
          onOpenChange={setIntakeOpen}
          onSubmitted={() => void load()}
        />
      )}
    </Main>
  )
}
