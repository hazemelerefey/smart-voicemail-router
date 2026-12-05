import { useCallback, useEffect, useState } from 'react'
import { Link } from '@tanstack/react-router'
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Award,
  Building2,
  CheckCircle2,
  Clock,
  RefreshCw,
  Users,
} from 'lucide-react'
import { useSvr } from '@/context/svr-provider'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Main } from '@/components/layout/main'
import { KpiCard } from '@/components/svr/kpi-card'
import { GradeTag, SVR_TAG_BASE } from '@/components/svr/status-badges'
import { OperatorProfileAvatar } from '@/components/svr/svr-avatars'
import { api, ApiError } from '@/lib/api'
import { formatPct } from '@/lib/taxonomy'
import type { WorkforceOverviewResponse } from '@/lib/types'
import { DepartmentDetailContent, formatResponseSpeed } from './department-detail'

export function DepartmentsOverviewPage() {
  const { user, locale, wsVersion } = useSvr()
  const L = (en: string, ar: string) => (locale === 'ar' ? ar : en)
  const [data, setData] = useState<WorkforceOverviewResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const res = await api.listDepartments()
      setData(res)
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : L('Failed to load departments.', 'تعذر تحميل الأقسام.'))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load, wsVersion])

  // Department Supervisor sees their own department scorecard page directly
  if (data && user?.role === 'supervisor' && data.departments.length === 1) {
    return (
      <Main>
        <DepartmentDetailContent
          department={data.departments[0]}
          isAdmin={false}
          locale={locale}
          onRefresh={() => void load()}
        />
      </Main>
    )
  }

  return (
    <Main>
      <div className='space-y-6'>
        <div className='flex flex-wrap items-center justify-between gap-3'>
          <div>
            <h1 className='text-2xl font-bold tracking-tight'>
              {L('Departments & Workforce Performance', 'الأقسام الإدارية وأداء الفرق')}
            </h1>
            <p className='text-sm text-muted-foreground'>
              {L(
                'Live productivity, SLA delay exposure, and specialist ratings across all 4 telecom departments.',
                'متابعة مباشرة لإنتاجية الفرق، الالتزام بمؤقتات المهلة، وتقييمات كل موظف في الأقسام الأربعة.'
              )}
            </p>
          </div>
          <Button variant='outline' size='sm' onClick={() => void load()}>
            <RefreshCw className='size-4' />
            {L('Refresh', 'تحديث')}
          </Button>
        </div>

        {error && (
          <Alert variant='destructive'>
            <AlertTriangle className='size-4' />
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}

        {loading && !data ? (
          <div className='py-12 text-center text-sm text-muted-foreground'>
            {L('Loading departments...', 'جاري تحميل الأقسام...')}
          </div>
        ) : data ? (
          <>
            <div className='grid gap-4 sm:grid-cols-2 lg:grid-cols-4'>
              <KpiCard
                title={L('Assigned Today', 'تذاكر اليوم')}
                icon={Activity}
                value={data.total_assigned_today}
                pill={{
                  label: L(`${data.department_count} departments`, `${data.department_count} أقسام`),
                  tone: 'blue',
                }}
              >
                {L(`${data.employee_count} active specialists`, `${data.employee_count} موظف مختص`)}
              </KpiCard>

              <KpiCard
                title={L('Resolved Today', 'المحلولة اليوم')}
                icon={CheckCircle2}
                value={data.total_resolved_today}
                pill={{
                  label: data.total_resolved_today > 0 ? L('Completed', 'منجزة') : L('Today', 'اليوم'),
                  tone: 'green',
                }}
              >
                {L('Closed across teams today', 'تم إنهاؤها عبر الفرق اليوم')}
              </KpiCard>

              <KpiCard
                title={L('Open Queue Load', 'التذاكر المفتوحة')}
                icon={Users}
                value={data.total_open_tickets}
                pill={{
                  label: L('Active queue', 'قيد العمل'),
                  tone: 'blue',
                }}
              >
                {L('Active assigned & unassigned tickets', 'تذاكر نشطة بانتظار الإغلاق')}
              </KpiCard>

              <KpiCard
                title={L('Overdue SLA Tickets', 'تذاكر متأخرة عن المهلة')}
                icon={Clock}
                value={data.total_overdue_open}
                pill={{
                  label: data.total_overdue_open > 0 ? L('Requires focus', 'تحتاج متابعة') : L('On time', 'ملتزم'),
                  tone: data.total_overdue_open > 0 ? 'red' : 'green',
                }}
              >
                {L('Callbacks past response target', 'تجاوزت مهلة معاودة الاتصال')}
              </KpiCard>
            </div>

            <div className='grid gap-4 md:grid-cols-2'>
              {data.departments.map((dept) => (
                <Card key={dept.department_id} className='flex flex-col justify-between transition-colors motion-reduce:transition-none hover:bg-surface-1/60'>
                  <CardHeader>
                    <div className='flex items-start justify-between gap-2'>
                      <div className='space-y-1'>
                        <CardTitle className='flex items-center gap-2 text-lg'>
                          <Building2 className='size-4 text-muted-foreground' />
                          {locale === 'ar' ? dept.name_ar : dept.name_en}
                        </CardTitle>
                        <CardDescription>{dept.description}</CardDescription>
                      </div>
                      <span
                        className={`${SVR_TAG_BASE} ${
                          dept.overdue_count > 0 ? 'bg-[#FF1744]' : 'bg-[#00C853]'
                        }`}
                      >
                        {dept.overdue_count > 0
                          ? L(`${dept.overdue_count} overdue`, `${dept.overdue_count} متأخرة`)
                          : L('On time', 'ملتزم')}
                      </span>
                    </div>
                  </CardHeader>
                  <CardContent className='space-y-4'>
                    <div className='grid grid-cols-4 gap-2 rounded-lg border bg-surface-1 p-3 text-center'>
                      <div>
                        <div className='text-xs text-muted-foreground'>{L('Team', 'الفريق')}</div>
                        <div className='font-mono text-sm font-semibold text-foreground tabular-nums'>{dept.employee_count}</div>
                      </div>
                      <div>
                        <div className='text-xs text-muted-foreground'>{L('Today', 'اليوم')}</div>
                        <div className='font-mono text-sm font-semibold text-foreground tabular-nums'>{dept.assigned_today}</div>
                      </div>
                      <div>
                        <div className='text-xs text-muted-foreground'>{L('Solved', 'محلولة')}</div>
                        <div className='font-mono text-sm font-semibold text-foreground tabular-nums'>
                          {dept.resolved_today}
                        </div>
                      </div>
                      <div>
                        <div className='text-xs text-muted-foreground'>{L('On-Time', 'الالتزام')}</div>
                        <div className='font-mono text-sm font-semibold text-foreground tabular-nums'>
                          {formatPct(dept.sla_compliance_rate)}
                        </div>
                      </div>
                    </div>

                    <div className='flex items-center justify-between text-xs text-muted-foreground'>
                      <span>
                        {L('Avg response:', 'متوسط الاستجابة:')}{' '}
                        <strong className='text-foreground'>
                          {formatResponseSpeed(dept.avg_response_seconds, locale)}
                        </strong>
                        {' · '}
                        {L('Score:', 'التقييم:')}{' '}
                        <strong className='text-foreground tabular-nums'>
                          {dept.performance_score !== undefined
                            ? `${dept.performance_score}%`
                            : dept.avg_performance_score !== null
                              ? `${Math.round(dept.avg_performance_score)}%`
                              : '-'}
                        </strong>
                      </span>
                      <Button variant='outline' size='sm' asChild>
                        <Link to='/departments/$slug' params={{ slug: dept.slug }}>
                          {L('Open Team', 'فتح القسم')}
                          <ArrowRight className='size-3.5 rtl:rotate-180' />
                        </Link>
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>

            <div className='grid gap-4 lg:grid-cols-2'>
              <Card>
                <CardHeader>
                  <CardTitle className='flex items-center gap-2 text-base'>
                    <Award className='size-4 text-muted-foreground' />
                    {L('Top Performing Specialists', 'أفضل الموظفين أداء')}
                  </CardTitle>
                </CardHeader>
                <CardContent className='space-y-2.5'>
                  {data.top_performers.length === 0 ? (
                    <p className='text-xs text-muted-foreground'>
                      {L('Performance ratings appear once specialists receive and resolve cases.', 'تظهر التقييمات بعد استلام الموظفين للحالات ومعالجتها.')}
                    </p>
                  ) : (
                    data.top_performers.map((emp) => (
                      <Link
                        key={emp.agent_id}
                        to='/employees/$id'
                        params={{ id: emp.agent_id }}
                        className='flex items-center justify-between gap-3 rounded-lg border border-border bg-surface-1 p-2.5 transition-colors motion-reduce:transition-none hover:bg-surface-2'
                      >
                        <div className='flex min-w-0 items-center gap-2.5'>
                          <OperatorProfileAvatar name={emp.name} role='agent' size={32} />
                          <div className='min-w-0'>
                            <div className='flex items-center gap-2 text-sm font-semibold text-foreground'>
                              <span className='font-mono text-xs text-muted-foreground'>{emp.employee_code}</span>
                              <span className='truncate'>{emp.name}</span>
                            </div>
                            <div className='truncate text-xs text-muted-foreground'>
                              {emp.department_name_en || ''} · {L(`Resolved ${emp.resolved_total}`, `أغلق ${emp.resolved_total}`)} · {L('On-time', 'الالتزام')} {formatPct(emp.sla_compliance_rate)}
                            </div>
                          </div>
                        </div>
                        <GradeTag grade={emp.rating_grade} score={emp.performance_score} />
                      </Link>
                    ))
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className='flex items-center gap-2 text-base'>
                    <AlertTriangle className='size-4 text-muted-foreground' />
                    {L('Delayed Callback Watchlist', 'مراقبة التأخيرات والموظفين المتأخرين')}
                  </CardTitle>
                </CardHeader>
                <CardContent className='space-y-2.5'>
                  {data.needs_attention.length === 0 ? (
                    <p className='text-xs text-muted-foreground'>
                      {L('Zero specialists currently have overdue callbacks.', 'لا يوجد موظفون متأخرون عن مهلة معاودة الاتصال حاليا.')}
                    </p>
                  ) : (
                    data.needs_attention.map((emp) => (
                      <Link
                        key={emp.agent_id}
                        to='/employees/$id'
                        params={{ id: emp.agent_id }}
                        className='flex items-center justify-between gap-3 rounded-lg border border-border bg-surface-1 p-2.5 transition-colors motion-reduce:transition-none hover:bg-surface-2'
                      >
                        <div className='flex min-w-0 items-center gap-2.5'>
                          <OperatorProfileAvatar name={emp.name} role='agent' size={32} />
                          <div className='min-w-0'>
                            <div className='flex items-center gap-2 text-sm font-semibold text-foreground'>
                              <span className='font-mono text-xs text-muted-foreground'>{emp.employee_code}</span>
                              <span className='truncate'>{emp.name}</span>
                            </div>
                            <div className='truncate text-xs text-muted-foreground'>
                              {L(
                                `${emp.overdue_open_count} overdue open · Delay rate ${formatPct(emp.delay_rate)}`,
                                `${emp.overdue_open_count} متأخرة · نسبة التأخير ${formatPct(emp.delay_rate)}`
                              )}
                            </div>
                          </div>
                        </div>
                        <span className={`${SVR_TAG_BASE} bg-[#FF1744] font-mono tabular-nums`}>
                          {formatPct(emp.delay_rate)}
                        </span>
                      </Link>
                    ))
                  )}
                </CardContent>
              </Card>
            </div>
          </>
        ) : null}
      </div>
    </Main>
  )
}
