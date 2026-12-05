import { useCallback, useEffect, useState } from 'react'
import { Link } from '@tanstack/react-router'
import {
  AlertTriangle,
  ArrowLeft,
  Award,
  CheckCircle2,
  Clock,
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
import { SlaCountdownBadge } from '@/components/svr/sla-badge'
import { TicketStatusText } from '@/components/svr/status-badges'
import { api, ApiError } from '@/lib/api'
import { labelForCategory } from '@/lib/i18n'
import { formatPct, formatUtcTimestamp } from '@/lib/taxonomy'
import type { EmployeePerformance } from '@/lib/types'
import { formatResponseSpeed, ratingBadgeClass } from './department-detail'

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
              <div className='flex flex-wrap items-center gap-2.5'>
                <span className='rounded-md bg-muted px-2 py-0.5 font-mono text-xs font-semibold'>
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
                <Award className='size-6 text-brand-accent' />
                <div>
                  <div className='text-xs text-muted-foreground'>{L('Performance Score', 'تقييم الأداء')}</div>
                  <div className='flex items-center gap-2'>
                    <span className='font-mono text-xl font-semibold tabular-nums'>
                      {emp.performance_score !== null ? `${emp.performance_score}%` : '-'}
                    </span>
                    <Badge variant='outline' className={ratingBadgeClass(emp.rating_grade)}>
                      {emp.rating_grade}
                    </Badge>
                  </div>
                </div>
              </div>
              <Button variant='outline' size='sm' onClick={() => void load()} aria-label={L('Refresh', 'تحديث')}>
                <RefreshCw className='size-4' />
              </Button>
            </div>
          </div>

          <div className='grid gap-4 sm:grid-cols-2 lg:grid-cols-6'>
            <Card>
              <CardHeader className='pb-2'>
                <CardDescription>{L('Assigned Today', 'مكلفة اليوم')}</CardDescription>
                <CardTitle className='text-2xl tabular-nums'>{emp.assigned_today}</CardTitle>
              </CardHeader>
              <CardContent className='text-xs text-muted-foreground'>
                {L(`All-time: ${emp.assigned_total}`, `الإجمالي: ${emp.assigned_total}`)}
              </CardContent>
            </Card>
            <Card>
              <CardHeader className='pb-2'>
                <CardDescription>{L('Resolved Today', 'محلولة اليوم')}</CardDescription>
                <CardTitle className='text-2xl tabular-nums text-emerald-600 dark:text-emerald-400'>
                  {emp.resolved_today}
                </CardTitle>
              </CardHeader>
              <CardContent className='text-xs text-muted-foreground'>
                <CheckCircle2 className='me-1 inline size-3.5 text-emerald-500' />
                {L(`All-time: ${emp.resolved_total}`, `الإجمالي: ${emp.resolved_total}`)}
              </CardContent>
            </Card>
            <Card>
              <CardHeader className='pb-2'>
                <CardDescription>{L('Open Queue', 'تذاكر مفتوحة')}</CardDescription>
                <CardTitle className='text-2xl tabular-nums'>{emp.open_unresolved}</CardTitle>
              </CardHeader>
              <CardContent className='text-xs text-muted-foreground'>
                {L(`Load ${emp.current_load}/${emp.capacity} · ${emp.follow_up_count} FU`, `الحمل ${emp.current_load}/${emp.capacity}`)}
              </CardContent>
            </Card>
            <Card>
              <CardHeader className='pb-2'>
                <CardDescription>{L('FCR & Attempts', 'الحل من أول مرة')}</CardDescription>
                <CardTitle className='text-2xl tabular-nums'>
                  {emp.fcr_rate !== null ? formatPct(emp.fcr_rate) : '-'}
                </CardTitle>
              </CardHeader>
              <CardContent className='text-xs text-muted-foreground'>
                <PhoneCall className='me-1 inline size-3.5' />
                {L('Avg attempts:', 'متوسط المحاولات:')}{' '}
                {emp.avg_attempts_to_resolve !== null ? `${emp.avg_attempts_to_resolve}x` : '-'}
              </CardContent>
            </Card>
            <Card>
              <CardHeader className='pb-2'>
                <CardDescription>{L('Response Speed', 'سرعة الاستجابة')}</CardDescription>
                <CardTitle className='text-2xl tabular-nums'>
                  {formatResponseSpeed(emp.avg_response_seconds, locale)}
                </CardTitle>
              </CardHeader>
              <CardContent className='text-xs text-muted-foreground'>
                <Clock className='me-1 inline size-3.5' />
                {L(`SLA met: ${formatPct(emp.sla_compliance_rate)}`, `الالتزام: ${formatPct(emp.sla_compliance_rate)}`)}
              </CardContent>
            </Card>
            <Card>
              <CardHeader className='pb-2'>
                <CardDescription>{L('Delay Rate', 'نسبة التأخير')}</CardDescription>
                <CardTitle
                  className={`text-2xl tabular-nums ${
                    emp.overdue_tickets_count > 0 ? 'text-[#FF1744]' : 'text-foreground'
                  }`}
                >
                  {formatPct(emp.delay_rate)}
                </CardTitle>
              </CardHeader>
              <CardContent className='text-xs text-muted-foreground'>
                {L(
                  `${emp.overdue_open_count} overdue active`,
                  `${emp.overdue_open_count} متأخرة نشطة`
                )}
              </CardContent>
            </Card>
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
