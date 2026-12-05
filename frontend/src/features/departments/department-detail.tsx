import { useCallback, useEffect, useState } from 'react'
import { Link } from '@tanstack/react-router'
import {
  AlertTriangle,
  ArrowLeft,
  Building2,
  CheckCircle2,
  Clock,
  RefreshCw,
  ShieldCheck,
  TrendingUp,
  Users,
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
import { api, ApiError } from '@/lib/api'
import { formatPct } from '@/lib/taxonomy'
import type { Locale } from '@/lib/i18n'
import type { DepartmentSummary } from '@/lib/types'

export function ratingBadgeClass(grade: string): string {
  switch (grade) {
    case 'A+':
    case 'A':
      return 'border-status-success/35 bg-status-success-bg text-status-success-fg'
    case 'B':
      return 'border-status-info/35 bg-status-info-bg text-status-info-fg'
    case 'C':
      return 'border-status-warning/35 bg-status-warning-bg text-status-warning-fg'
    case 'D':
      return 'border-status-urgent/35 bg-status-urgent-bg text-status-urgent-fg'
    default:
      return 'border-border bg-muted text-muted-foreground'
  }
}

export function formatResponseSpeed(seconds: number | null | undefined, locale: string): string {
  if (seconds === null || seconds === undefined) return '-'
  const mins = Math.round(seconds / 60)
  if (mins < 60) {
    return locale === 'ar' ? `${mins} د` : `${mins}m`
  }
  const hrs = Math.floor(mins / 60)
  const rem = mins % 60
  return locale === 'ar' ? `${hrs} س ${rem} د` : `${hrs}h ${rem}m`
}

export function DepartmentDetailContent({
  department,
  isAdmin,
  locale,
  onRefresh,
}: {
  department: DepartmentSummary
  isAdmin: boolean
  locale: 'en' | 'ar' | Locale
  onRefresh?: () => void
}) {
  const L = (en: string, ar: string) => (locale === 'ar' ? ar : en)

  return (
    <div className='space-y-6'>
      <div className='flex flex-wrap items-start justify-between gap-3'>
        <div className='space-y-1.5'>
          {isAdmin && (
            <Button variant='ghost' size='sm' className='-ms-2 h-7 px-2 text-xs text-muted-foreground' asChild>
              <Link to='/departments'>
                <ArrowLeft className='size-3.5' />
                {L('All Departments', 'كل الأقسام')}
              </Link>
            </Button>
          )}
          <div className='flex flex-wrap items-center gap-2.5'>
            <Building2 className='size-6 text-brand-accent' />
            <h1 className='text-2xl font-semibold tracking-tight'>
              {locale === 'ar' ? department.name_ar : department.name_en}
            </h1>
            <Badge
              variant='outline'
              className={
                department.is_technical
                  ? 'border-status-info/40 bg-status-info-bg text-status-info-fg'
                  : 'border-status-warning/40 bg-status-warning-bg text-status-warning-fg'
              }
            >
              {department.is_technical
                ? L('Technical + Customer Care', 'مهارات تقنية + تواصل')
                : L('Customer Care Only', 'رعاية العملاء والتواصل فقط')}
            </Badge>
          </div>
          <p className='max-w-2xl text-sm text-muted-foreground'>{department.description}</p>
        </div>
        {onRefresh && (
          <Button variant='outline' size='sm' onClick={onRefresh}>
            <RefreshCw className='size-4' />
            {L('Refresh', 'تحديث')}
          </Button>
        )}
      </div>

      <div className='grid gap-4 sm:grid-cols-2 lg:grid-cols-5'>
        <Card>
          <CardHeader className='pb-2'>
            <CardDescription>{L('Assigned Today', 'المكلفة اليوم')}</CardDescription>
            <CardTitle className='text-2xl tabular-nums'>{department.assigned_today}</CardTitle>
          </CardHeader>
          <CardContent className='text-xs text-muted-foreground'>
            {L(`Total history: ${department.total_tickets}`, `الإجمالي: ${department.total_tickets}`)}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className='pb-2'>
            <CardDescription>{L('Resolved Today', 'المحلولة اليوم')}</CardDescription>
            <CardTitle className='text-2xl tabular-nums text-status-success-fg'>
              {department.resolved_today}
            </CardTitle>
          </CardHeader>
          <CardContent className='text-xs text-muted-foreground'>
            <CheckCircle2 className='me-1 inline size-3.5 text-status-success' />
            {L(`Open active: ${department.open_tickets}`, `مفتوحة حاليا: ${department.open_tickets}`)}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className='pb-2'>
            <CardDescription>{L('Overdue Cases', 'حالات متأخرة')}</CardDescription>
            <CardTitle
              className={`text-2xl tabular-nums ${
                department.overdue_count > 0 ? 'text-status-urgent-fg' : 'text-foreground'
              }`}
            >
              {department.overdue_count}
            </CardTitle>
          </CardHeader>
          <CardContent className='text-xs text-muted-foreground'>
            <AlertTriangle className='me-1 inline size-3.5 text-status-warning' />
            {L(`Delay rate: ${formatPct(department.delay_rate)}`, `نسبة التأخير: ${formatPct(department.delay_rate)}`)}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className='pb-2'>
            <CardDescription>{L('On-Time Rate', 'الالتزام بالمهلة')}</CardDescription>
            <CardTitle className='text-2xl tabular-nums'>
              {formatPct(department.sla_compliance_rate)}
            </CardTitle>
          </CardHeader>
          <CardContent className='text-xs text-muted-foreground'>
            <Clock className='me-1 inline size-3.5' />
            {L('Avg response:', 'متوسط الاستجابة:')}{' '}
            {formatResponseSpeed(department.avg_response_seconds, locale)}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className='pb-2'>
            <CardDescription>{L('Team Score', 'متوسط تقييم الفريق')}</CardDescription>
            <CardTitle className='text-2xl tabular-nums'>
              {department.performance_score !== undefined
                ? `${department.performance_score}%`
                : department.avg_performance_score !== null
                  ? `${Math.round(department.avg_performance_score)}%`
                  : '-'}
            </CardTitle>
          </CardHeader>
          <CardContent className='text-xs text-muted-foreground'>
            <Users className='me-1 inline size-3.5' />
            {L(
              `${department.active_employee_count}/${department.employee_count} active specialists`,
              `${department.active_employee_count}/${department.employee_count} موظف نشط`
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <div className='flex flex-wrap items-center justify-between gap-2'>
            <div>
              <CardTitle className='flex items-center gap-2 text-base'>
                <TrendingUp className='size-4 text-brand-accent' />
                {L('Specialist Team Scorecards & Ratings', 'لوحة أداء وتقييم الموظفين')}
              </CardTitle>
              <CardDescription>
                {L(
                  'Click any specialist to open their live response speed, callback deadlines, and score breakdown.',
                  'اضغط على أي موظف لعرض مؤقتات الاستجابة وسرعة المعاودة وتفاصيل التقييم.'
                )}
              </CardDescription>
            </div>
            <Badge variant='outline' className='gap-1 text-xs'>
              <ShieldCheck className='size-3.5 text-status-success' />
              {L('Assigned by Skill', 'توزيع حسب المهارات')}
            </Badge>
          </div>
        </CardHeader>
        <CardContent className='overflow-x-auto'>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>{L('Employee', 'الموظف')}</TableHead>
                <TableHead>{L('Skills & Shift', 'المهارات والوردية')}</TableHead>
                <TableHead className='text-end tabular-nums'>{L('Today', 'اليوم')}</TableHead>
                <TableHead className='text-end tabular-nums'>{L('Solved', 'محلولة')}</TableHead>
                <TableHead className='text-end tabular-nums'>{L('Open', 'مفتوحة')}</TableHead>
                <TableHead className='text-end tabular-nums'>{L('Avg Attempts', 'متوسط المحاولات')}</TableHead>
                <TableHead className='text-end tabular-nums'>{L('Resp Speed', 'سرعة الرد')}</TableHead>
                <TableHead className='text-end tabular-nums'>{L('Delay Rate', 'نسبة التأخير')}</TableHead>
                <TableHead className='text-end tabular-nums'>{L('Rating', 'التقييم')}</TableHead>
                <TableHead className='text-end'>{L('Dashboard', 'التفاصيل')}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {department.employees.map((emp) => (
                <TableRow key={emp.agent_id}>
                  <TableCell>
                    <div className='space-y-0.5'>
                      <div className='flex items-center gap-2'>
                        <span className='rounded bg-muted px-1.5 py-0.5 font-mono text-xs font-medium'>
                          {emp.employee_code || 'EMP'}
                        </span>
                        <Link
                          to='/employees/$id'
                          params={{ id: emp.agent_id }}
                          className='font-medium hover:underline'
                        >
                          {emp.name}
                        </Link>
                      </div>
                      <p className='text-xs text-muted-foreground'>{emp.job_title}</p>
                    </div>
                  </TableCell>
                  <TableCell>
                    <div className='flex max-w-[260px] flex-wrap gap-1'>
                      <Badge variant='secondary' className='text-xs capitalize'>
                        {emp.shift} · {emp.experience_level}
                      </Badge>
                      {department.is_technical &&
                        emp.tech_skills.slice(0, 2).map((sk) => (
                          <Badge key={sk} variant='outline' className='text-xs'>
                            {sk.replace(/_/g, ' ')}
                          </Badge>
                        ))}
                      {emp.soft_skills.slice(0, 2).map((sk) => (
                        <Badge
                          key={sk}
                          variant='outline'
                          className='border-border text-xs text-foreground/85'
                        >
                          {sk.replace(/_/g, ' ')}
                        </Badge>
                      ))}
                    </div>
                  </TableCell>
                  <TableCell className='text-end font-mono text-sm tabular-nums'>
                    {emp.assigned_today}
                  </TableCell>
                  <TableCell className='text-end font-mono text-sm tabular-nums text-status-success-fg'>
                    {emp.resolved_today}
                  </TableCell>
                  <TableCell className='text-end font-mono text-sm tabular-nums'>
                    {emp.open_unresolved}
                    {emp.follow_up_count > 0 && (
                      <span className='ms-1 text-xs text-status-warning-fg'>
                        ({emp.follow_up_count})
                      </span>
                    )}
                  </TableCell>
                  <TableCell className='text-end font-mono text-xs tabular-nums'>
                    {emp.avg_attempts_to_resolve !== null ? `${emp.avg_attempts_to_resolve}x` : '-'}
                  </TableCell>
                  <TableCell className='text-end font-mono text-xs tabular-nums'>
                    {formatResponseSpeed(emp.avg_response_seconds, locale)}
                  </TableCell>
                  <TableCell className='text-end font-mono text-xs tabular-nums'>
                    <span className={emp.overdue_open_count > 0 ? 'font-semibold text-status-urgent-fg' : ''}>
                      {formatPct(emp.delay_rate)}
                    </span>
                  </TableCell>
                  <TableCell className='text-end'>
                    <Badge variant='outline' className={`font-mono ${ratingBadgeClass(emp.rating_grade)}`}>
                      {emp.rating_grade}
                      {emp.performance_score !== null ? ` · ${emp.performance_score}` : ''}
                    </Badge>
                  </TableCell>
                  <TableCell className='text-end'>
                    <Button variant='outline' size='sm' asChild>
                      <Link to='/employees/$id' params={{ id: emp.agent_id }}>
                        {L('Scorecard', 'لوحة الأداء')}
                      </Link>
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  )
}

export function DepartmentDetailPage({ slug }: { slug: string }) {
  const { user, locale, wsVersion } = useSvr()
  const L = (en: string, ar: string) => (locale === 'ar' ? ar : en)
  const [department, setDepartment] = useState<DepartmentSummary | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const data = await api.getDepartment(slug)
      setDepartment(data)
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : L('Failed to load department.', 'تعذر تحميل بيانات القسم.'))
    } finally {
      setLoading(false)
    }
  }, [slug])

  useEffect(() => {
    void load()
  }, [load, wsVersion])

  return (
    <Main>
      {loading && !department ? (
        <div className='py-12 text-center text-sm text-muted-foreground'>
          {L('Loading department dashboard...', 'جاري تحميل لوحة القسم...')}
        </div>
      ) : error || !department ? (
        <Alert variant='destructive'>
          <AlertTriangle className='size-4' />
          <AlertDescription>{error || L('Department not found.', 'القسم غير موجود.')}</AlertDescription>
        </Alert>
      ) : (
        <DepartmentDetailContent
          department={department}
          isAdmin={user?.role === 'admin'}
          locale={locale}
          onRefresh={() => void load()}
        />
      )}
    </Main>
  )
}
