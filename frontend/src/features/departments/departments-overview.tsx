import { useCallback, useEffect, useState } from 'react'
import { Link } from '@tanstack/react-router'
import {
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
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Main } from '@/components/layout/main'
import { api, ApiError } from '@/lib/api'
import { formatPct } from '@/lib/taxonomy'
import type { WorkforceOverviewResponse } from '@/lib/types'
import { DepartmentDetailContent, formatResponseSpeed, ratingBadgeClass } from './department-detail'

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
              <Card>
                <CardHeader className='pb-2'>
                  <CardDescription>{L('Assigned Today', 'تذاكر اليوم')}</CardDescription>
                  <CardTitle className='text-2xl tabular-nums'>{data.total_assigned_today}</CardTitle>
                </CardHeader>
                <CardContent className='text-xs text-muted-foreground'>
                  {L(`${data.department_count} departments · ${data.employee_count} employees`, `${data.department_count} أقسام · ${data.employee_count} موظف`)}
                </CardContent>
              </Card>
              <Card>
                <CardHeader className='pb-2'>
                  <CardDescription>{L('Resolved Today', 'المحلولة اليوم')}</CardDescription>
                  <CardTitle className='text-2xl tabular-nums text-emerald-600 dark:text-emerald-400'>
                    {data.total_resolved_today}
                  </CardTitle>
                </CardHeader>
                <CardContent className='text-xs text-muted-foreground'>
                  <CheckCircle2 className='me-1 inline size-3.5 text-emerald-500' />
                  {L('Closed across teams today', 'تم إنهاؤها عبر الفرق اليوم')}
                </CardContent>
              </Card>
              <Card>
                <CardHeader className='pb-2'>
                  <CardDescription>{L('Open Queue Load', 'التذاكر المفتوحة')}</CardDescription>
                  <CardTitle className='text-2xl tabular-nums'>{data.total_open_tickets}</CardTitle>
                </CardHeader>
                <CardContent className='text-xs text-muted-foreground'>
                  <Users className='me-1 inline size-3.5' />
                  {L('Active assigned & unassigned tickets', 'تذاكر نشطة بانتظار الإغلاق')}
                </CardContent>
              </Card>
              <Card>
                <CardHeader className='pb-2'>
                  <CardDescription>{L('Overdue SLA Tickets', 'تذاكر متأخرة عن المهلة')}</CardDescription>
                  <CardTitle
                    className={`text-2xl tabular-nums ${
                      data.total_overdue_open > 0 ? 'text-status-urgent-fg' : 'text-foreground'
                    }`}
                  >
                    {data.total_overdue_open}
                  </CardTitle>
                </CardHeader>
                <CardContent className='text-xs text-muted-foreground'>
                  <Clock className='me-1 inline size-3.5 text-status-urgent' />
                  {L('Callbacks past response target', 'تجاوزت مهلة معاودة الاتصال')}
                </CardContent>
              </Card>
            </div>

            <div className='grid gap-4 md:grid-cols-2'>
              {data.departments.map((dept) => (
                <Card key={dept.department_id} className='flex flex-col justify-between transition-colors motion-reduce:transition-none hover:border-brand-accent/60'>
                  <CardHeader>
                    <div className='flex items-start justify-between gap-2'>
                      <div className='space-y-1'>
                        <CardTitle className='flex items-center gap-2 text-lg'>
                          <Building2 className='size-4 text-brand-accent' />
                          {locale === 'ar' ? dept.name_ar : dept.name_en}
                        </CardTitle>
                        <CardDescription>{dept.description}</CardDescription>
                      </div>
                      <Badge
                        variant='outline'
                        className={
                          dept.overdue_count > 0
                            ? 'border-status-urgent/40 bg-status-urgent-bg text-status-urgent-fg'
                            : 'border-status-success/35 bg-status-success-bg text-status-success-fg'
                        }
                      >
                        {dept.overdue_count > 0
                          ? L(`${dept.overdue_count} overdue`, `${dept.overdue_count} متأخرة`)
                          : L('On time', 'ملتزم')}
                      </Badge>
                    </div>
                  </CardHeader>
                  <CardContent className='space-y-4'>
                    <div className='grid grid-cols-4 gap-2 rounded-lg border bg-surface-1 p-3 text-center'>
                      <div>
                        <div className='text-xs text-muted-foreground'>{L('Team', 'الفريق')}</div>
                        <div className='font-mono text-sm font-semibold tabular-nums'>{dept.employee_count}</div>
                      </div>
                      <div>
                        <div className='text-xs text-muted-foreground'>{L('Today', 'اليوم')}</div>
                        <div className='font-mono text-sm font-semibold tabular-nums'>{dept.assigned_today}</div>
                      </div>
                      <div>
                        <div className='text-xs text-muted-foreground'>{L('Solved', 'محلولة')}</div>
                        <div className='font-mono text-sm font-semibold tabular-nums text-status-success-fg'>
                          {dept.resolved_today}
                        </div>
                      </div>
                      <div>
                        <div className='text-xs text-muted-foreground'>{L('On-Time', 'الالتزام')}</div>
                        <div className='font-mono text-sm font-semibold tabular-nums'>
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
                    <Award className='size-4 text-status-success' />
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
                        className='flex items-center justify-between rounded-lg border p-2.5 transition-colors motion-reduce:transition-none hover:bg-accent/50'
                      >
                        <div>
                          <div className='flex items-center gap-2 text-sm font-semibold'>
                            <span className='font-mono text-xs text-muted-foreground'>{emp.employee_code}</span>
                            <span>{emp.name}</span>
                          </div>
                          <div className='text-xs text-muted-foreground'>
                            {emp.department_name_en || ''} · {L(`Resolved ${emp.resolved_total}`, `أغلق ${emp.resolved_total}`)} · {L('On-time', 'الالتزام')} {formatPct(emp.sla_compliance_rate)}
                          </div>
                        </div>
                        <Badge variant='outline' className={ratingBadgeClass(emp.rating_grade)}>
                          {emp.rating_grade} · {emp.performance_score}%
                        </Badge>
                      </Link>
                    ))
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className='flex items-center gap-2 text-base'>
                    <AlertTriangle className='size-4 text-status-urgent' />
                    {L('Delayed Callback Watchlist', 'مراقبة التأخيرات والموظفين المتأخرين')}
                  </CardTitle>
                </CardHeader>
                <CardContent className='space-y-2.5'>
                  {data.needs_attention.length === 0 ? (
                    <p className='text-xs text-status-success-fg'>
                      {L('Zero specialists currently have overdue callbacks.', 'لا يوجد موظفون متأخرون عن مهلة معاودة الاتصال حاليا.')}
                    </p>
                  ) : (
                    data.needs_attention.map((emp) => (
                      <Link
                        key={emp.agent_id}
                        to='/employees/$id'
                        params={{ id: emp.agent_id }}
                        className='flex items-center justify-between rounded-lg border border-status-urgent/30 bg-status-urgent-bg p-2.5 transition-colors motion-reduce:transition-none hover:opacity-90'
                      >
                        <div>
                          <div className='flex items-center gap-2 text-sm font-semibold text-status-urgent-fg'>
                            <span className='font-mono text-xs'>{emp.employee_code}</span>
                            <span>{emp.name}</span>
                          </div>
                          <div className='text-xs text-muted-foreground'>
                            {L(
                              `${emp.overdue_open_count} overdue open · Delay rate ${formatPct(emp.delay_rate)}`,
                              `${emp.overdue_open_count} متأخرة · نسبة التأخير ${formatPct(emp.delay_rate)}`
                            )}
                          </div>
                        </div>
                        <Badge variant='outline' className='border-status-urgent/40 text-status-urgent-fg'>
                          {formatPct(emp.delay_rate)}
                        </Badge>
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
