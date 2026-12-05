import { useCallback, useEffect, useState } from 'react'
import { Link } from '@tanstack/react-router'
import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  Award,
  CheckCircle2,
  Clock,
  Layers,
  PhoneCall,
  RefreshCw,
} from 'lucide-react'
import { useSvr } from '@/context/svr-provider'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Main } from '@/components/layout/main'
import { KpiCard } from '@/components/svr/kpi-card'
import { SlaCountdownBadge } from '@/components/svr/sla-badge'
import { GradeTag, TicketStatusText } from '@/components/svr/status-badges'
import { OperatorProfileAvatar } from '@/components/svr/svr-avatars'
import { api, ApiError } from '@/lib/api'
import { labelForCategory } from '@/lib/i18n'
import { formatPct, formatUtcTimestamp } from '@/lib/taxonomy'
import type { EmployeePerformance } from '@/lib/types'
import { formatResponseSpeed } from './department-detail'

export function EmployeePerformancePage({ agentId }: { agentId: string }) {
  const { user, locale, wsVersion } = useSvr()
  const L = (en: string, ar: string) => (locale === 'ar' ? ar : en)
  const [emp, setEmp] = useState<EmployeePerformance | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const data = await api.getEmployeePerformance(agentId)
      setEmp(data)
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : L('Failed to load employee scorecard.', 'تعذر تحميل لوحة الموظف.'))
    } finally {
      setLoading(false)
    }
  }, [agentId])

  useEffect(() => {
    void load()
  }, [load, wsVersion])

  return (
    <Main>
      {loading && !emp ? (
        <div className='py-12 text-center text-sm text-muted-foreground'>
          {L('Loading employee scorecard...', 'جاري تحميل لوحة تقييم الموظف...')}
        </div>
      ) : error || !emp ? (
        <Alert variant='destructive'>
          <AlertTriangle className='size-4' />
          <AlertDescription>{error || L('Employee not found.', 'الموظف غير موجود.')}</AlertDescription>
        </Alert>
      ) : (
        <div className='space-y-6'>
          <div className='flex flex-wrap items-start justify-between gap-4'>
            <div className='space-y-1.5'>
              {user?.role !== 'agent' && emp.department_slug && (
                <Button variant='ghost' size='sm' className='-ms-2 h-7 px-2 text-xs text-muted-foreground' asChild>
                  <Link to='/departments/$slug' params={{ slug: emp.department_slug }}>
                    <ArrowLeft className='size-3.5' />
                    {locale === 'ar'
                      ? emp.department_name_ar || emp.department_name_en
                      : emp.department_name_en}
                  </Link>
                </Button>
              )}
              <div className='flex items-center gap-3.5'>
                <OperatorProfileAvatar name={emp.name} role='agent' size={48} rounded='xl' />
                <div className='space-y-1'>
                  <div className='flex flex-wrap items-center gap-2.5'>
                    <span className='rounded-md bg-muted px-2 py-0.5 font-mono text-xs font-semibold text-foreground'>
                      {emp.employee_code || 'EMP'}
                    </span>
                    <h1 className='text-2xl font-bold tracking-tight'>{emp.name}</h1>
                    <Badge variant='outline' className='capitalize'>
                      {emp.shift} · {emp.experience_level}
                    </Badge>
                  </div>
                  <p className='text-sm text-muted-foreground'>
                    {emp.job_title} {emp.email ? `· ${emp.email}` : ''}
                  </p>
                </div>
              </div>
              <div className='flex flex-wrap gap-1.5 pt-1'>
                {emp.tech_skills.map((sk) => (
                  <Badge key={sk} variant='secondary' className='text-xs'>
                    {sk.replace(/_/g, ' ')}
                  </Badge>
                ))}
                {emp.soft_skills.map((sk) => (
                  <Badge key={sk} variant='outline' className='border-border text-xs'>
                    {sk.replace(/_/g, ' ')}
                  </Badge>
                ))}
              </div>
            </div>

            <div className='flex items-center gap-3'>
              <div className='flex items-center gap-3 rounded-xl border bg-card px-4 py-3'>
                <Award className='size-5 text-muted-foreground' />
                <div>
                  <div className='text-xs text-muted-foreground'>{L('Performance Score', 'تقييم الأداء')}</div>
                  <div className='flex items-center gap-2'>
                    <span className='font-mono text-xl font-semibold text-foreground tabular-nums'>
                      {emp.performance_score !== null ? `${emp.performance_score}%` : '-'}
                    </span>
                    <GradeTag grade={emp.rating_grade} />
                  </div>
                </div>
              </div>
              <Button variant='outline' size='sm' onClick={() => void load()} aria-label={L('Refresh', 'تحديث')}>
                <RefreshCw className='size-4' />
              </Button>
            </div>
          </div>

          <div className='grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6'>
            <KpiCard
              title={L('Assigned Today', 'مكلفة اليوم')}
              icon={Activity}
              value={emp.assigned_today}
              pill={{
                label: L('Today', 'اليوم'),
                tone: 'blue',
              }}
            >
              {L(`All-time: ${emp.assigned_total}`, `الإجمالي: ${emp.assigned_total}`)}
            </KpiCard>

            <KpiCard
              title={L('Resolved Today', 'محلولة اليوم')}
              icon={CheckCircle2}
              value={emp.resolved_today}
              pill={{
                label: emp.resolved_today > 0 ? L('Completed', 'منجزة') : L('Today', 'اليوم'),
                tone: 'green',
              }}
            >
              {L(`All-time: ${emp.resolved_total}`, `الإجمالي: ${emp.resolved_total}`)}
            </KpiCard>

            <KpiCard
              title={L('Open Queue', 'تذاكر مفتوحة')}
              icon={Layers}
              value={emp.open_unresolved}
              pill={{
                label: L(`${emp.current_load}/${emp.capacity} load`, `${emp.current_load}/${emp.capacity} السعة`),
                tone: emp.open_unresolved > 0 ? 'blue' : 'green',
              }}
            >
              {L(`${emp.follow_up_count} follow-up cases`, `${emp.follow_up_count} حالة متابعة`)}
            </KpiCard>

            <KpiCard
              title={L('FCR & Attempts', 'الحل من أول مرة')}
              icon={PhoneCall}
              value={emp.fcr_rate !== null ? formatPct(emp.fcr_rate) : '-'}
              pill={{
                label:
                  emp.fcr_rate === null
                    ? L('Pending', 'قيد القياس')
                    : emp.fcr_rate >= 0.75
                      ? L('Strong', 'ممتاز')
                      : L('In review', 'قيد المتابعة'),
                tone: emp.fcr_rate !== null && emp.fcr_rate < 0.75 ? 'orange' : 'green',
              }}
            >
              {L('Avg attempts:', 'متوسط المحاولات:')}{' '}
              {emp.avg_attempts_to_resolve !== null ? `${emp.avg_attempts_to_resolve}x` : '-'}
            </KpiCard>

            <KpiCard
              title={L('Response Speed', 'سرعة الاستجابة')}
              icon={Clock}
              value={formatResponseSpeed(emp.avg_response_seconds, locale)}
              pill={{
                label:
                  emp.sla_compliance_rate >= 0.8
                    ? L(`SLA ${formatPct(emp.sla_compliance_rate)}`, `التزام ${formatPct(emp.sla_compliance_rate)}`)
                    : L(`SLA ${formatPct(emp.sla_compliance_rate)}`, `التزام ${formatPct(emp.sla_compliance_rate)}`),
                tone: emp.sla_compliance_rate >= 0.8 ? 'green' : 'orange',
              }}
            >
              {L(`SLA met: ${formatPct(emp.sla_compliance_rate)}`, `الالتزام: ${formatPct(emp.sla_compliance_rate)}`)}
            </KpiCard>

            <KpiCard
              title={L('Delay Rate', 'نسبة التأخير')}
              icon={AlertTriangle}
              value={formatPct(emp.delay_rate)}
              pill={{
                label:
                  emp.overdue_open_count > 0
                    ? L(`${emp.overdue_open_count} overdue`, `${emp.overdue_open_count} متأخرة`)
                    : L('On time', 'ملتزم'),
                tone: emp.overdue_tickets_count > 0 ? 'red' : 'green',
              }}
            >
              {L(
                `${emp.overdue_open_count} overdue active`,
                `${emp.overdue_open_count} متأخرة نشطة`
              )}
            </KpiCard>
          </div>

          <Card>
            <CardHeader>
              <CardTitle className='text-base'>
                {L('Per-Ticket Live SLA Countdown & Delay Breakdown', 'مؤقتات المهلة وتفاصيل التأخير لكل تذكرة')}
              </CardTitle>
              <CardDescription>
                {L(
                  'Negative red timers indicate overdue callbacks requiring immediate action.',
                  'المؤقت الأحمر السالب يوضح التذاكر المتأخرة عن مهلة معاودة الاتصال.'
                )}
              </CardDescription>
            </CardHeader>
            <CardContent className='overflow-x-auto'>
              {emp.ticket_sla_breakdown.length === 0 ? (
                <p className='py-6 text-center text-sm text-muted-foreground'>
                  {L('No open or delayed tickets for this specialist.', 'لا توجد تذاكر مفتوحة أو متأخرة لهذا الموظف.')}
                </p>
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>{L('Ticket', 'التذكرة')}</TableHead>
                      <TableHead>{L('Status', 'الحالة')}</TableHead>
                      <TableHead>{L('SLA Countdown', 'مؤقت المهلة')}</TableHead>
                      <TableHead className='text-end tabular-nums'>{L('Target', 'الهدف')}</TableHead>
                      <TableHead className='text-end tabular-nums'>{L('Attempts', 'المحاولات')}</TableHead>
                      <TableHead className='text-end'>{L('Created', 'تاريخ الإنشاء')}</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {emp.ticket_sla_breakdown.map((item) => (
                      <TableRow key={item.ticket_id}>
                        <TableCell>
                          <Link
                            to='/tickets/$id'
                            params={{ id: item.ticket_id }}
                            className='font-medium hover:underline'
                          >
                            {labelForCategory(item.complaint_category, locale)}{' '}
                            <span className='font-mono text-xs text-muted-foreground'>
                              #{item.ticket_id.slice(0, 8)}
                            </span>
                          </Link>
                        </TableCell>
                        <TableCell>
                          <TicketStatusText status={item.status} locale={locale} />
                        </TableCell>
                        <TableCell>
                          <SlaCountdownBadge
                            createdAt={item.created_at || new Date().toISOString()}
                            priority={item.queue_priority}
                            status={item.status}
                            slaTargetMinutes={item.sla_target_minutes}
                            slaState={item.sla_state}
                            responseTimeSeconds={item.response_time_seconds}
                            slaRemainingSeconds={item.sla_remaining_seconds}
                            locale={locale}
                          />
                        </TableCell>
                        <TableCell className='text-end font-mono text-xs tabular-nums'>
                          {item.sla_target_minutes ? `${item.sla_target_minutes}m` : '-'}
                        </TableCell>
                        <TableCell className='text-end font-mono text-xs tabular-nums'>
                          {item.callback_attempts_count}
                        </TableCell>
                        <TableCell className='text-end text-xs text-muted-foreground'>
                          {item.created_at ? formatUtcTimestamp(item.created_at, locale) : '-'}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </Main>
  )
}
