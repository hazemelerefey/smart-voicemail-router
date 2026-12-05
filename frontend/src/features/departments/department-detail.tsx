import { useCallback, useEffect, useState } from 'react'
import { Link } from '@tanstack/react-router'
import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  Award,
  Building2,
  CheckCircle2,
  Clock,
  RefreshCw,
  ShieldCheck,
  TrendingUp,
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
import { GradeTag, gradeTagBg, SVR_TAG_BASE } from '@/components/svr/status-badges'
import { OperatorProfileAvatar } from '@/components/svr/svr-avatars'
import { api, ApiError } from '@/lib/api'
import { formatPct } from '@/lib/taxonomy'
import type { Locale } from '@/lib/i18n'
import type { DepartmentSummary } from '@/lib/types'

export function ratingBadgeClass(grade: string): string {
  return `${SVR_TAG_BASE} ${gradeTagBg(grade)}`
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
            <Building2 className='size-5 text-muted-foreground' />
            <h1 className='text-2xl font-semibold tracking-tight'>
              {locale === 'ar' ? department.name_ar : department.name_en}
            </h1>
            <span
              className={`${SVR_TAG_BASE} ${
                department.is_technical ? 'bg-[#0288D1]' : 'bg-[#00BFA5]'
              }`}
            >
              {department.is_technical
                ? L('Technical + Customer Care', 'مهارات تقنية + تواصل')
                : L('Customer Care Only', 'رعاية العملاء والتواصل فقط')}
            </span>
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
        <KpiCard
          title={L('Assigned Today', 'المكلفة اليوم')}
          icon={Activity}
          value={department.assigned_today}
          pill={{
            label: L('Today queue', 'حالات اليوم'),
            tone: 'blue',
          }}
        >
          {L(`Total history: ${department.total_tickets}`, `الإجمالي: ${department.total_tickets}`)}
        </KpiCard>

        <KpiCard
          title={L('Resolved Today', 'المحلولة اليوم')}
          icon={CheckCircle2}
          value={department.resolved_today}
          pill={{
            label: department.resolved_today > 0 ? L('Completed', 'منجزة') : L('Today', 'اليوم'),
            tone: 'green',
          }}
        >
          {L(`Open active: ${department.open_tickets}`, `مفتوحة حاليا: ${department.open_tickets}`)}
        </KpiCard>

        <KpiCard
          title={L('Overdue Cases', 'حالات متأخرة')}
          icon={AlertTriangle}
          value={department.overdue_count}
          pill={{
            label: department.overdue_count > 0 ? L('Needs action', 'تحتاج متابعة') : L('On time', 'ملتزم'),
            tone: department.overdue_count > 0 ? 'red' : 'green',
          }}
        >
          {L(`Delay rate: ${formatPct(department.delay_rate)}`, `نسبة التأخير: ${formatPct(department.delay_rate)}`)}
        </KpiCard>

        <KpiCard
          title={L('On-Time Rate', 'الالتزام بالمهلة')}
          icon={Clock}
          value={formatPct(department.sla_compliance_rate)}
          pill={{
            label: department.sla_compliance_rate >= 0.8 ? L('Healthy', 'ممتاز') : L('Needs focus', 'يحتاج متابعة'),
            tone: department.sla_compliance_rate >= 0.8 ? 'green' : 'orange',
          }}
        >
          {L('Avg response:', 'متوسط الاستجابة:')}{' '}
          {formatResponseSpeed(department.avg_response_seconds, locale)}
        </KpiCard>

        <KpiCard
          title={L('Team Score', 'متوسط تقييم الفريق')}
          icon={Award}
          value={
            department.performance_score !== undefined
              ? `${department.performance_score}%`
              : department.avg_performance_score !== null
                ? `${Math.round(department.avg_performance_score)}%`
                : '-'
          }
          pill={{
            label: L(`${department.active_employee_count}/${department.employee_count} active`, `${department.active_employee_count}/${department.employee_count} نشط`),
            tone: 'blue',
          }}
        >
          {L('Live department team score', 'متوسط تقييم الفريق المباشر')}
        </KpiCard>
      </div>

      <Card>
        <CardHeader>
          <div className='flex flex-wrap items-center justify-between gap-2'>
            <div>
              <CardTitle className='flex items-center gap-2 text-base'>
                <TrendingUp className='size-4 text-muted-foreground' />
                {L('Specialist Team Scorecards & Ratings', 'لوحة أداء وتقييم الموظفين')}
              </CardTitle>
              <CardDescription>
                {L(
                  'Click any specialist to open their live response speed, callback deadlines, and score breakdown.',
                  'اضغط على أي موظف لعرض مؤقتات الاستجابة وسرعة المعاودة وتفاصيل التقييم.'
                )}
              </CardDescription>
            </div>
            <span className={`${SVR_TAG_BASE} bg-[#616161]`}>
              <ShieldCheck className='size-3 shrink-0' />
              {L('Assigned by Skill', 'توزيع حسب المهارات')}
            </span>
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
                    <div className='flex items-center gap-2.5'>
                      <OperatorProfileAvatar name={emp.name} role='agent' size={30} />
                      <div className='space-y-0.5'>
                        <div className='flex items-center gap-2'>
                          <span className='rounded bg-muted px-1.5 py-0.5 font-mono text-xs font-medium text-foreground'>
                            {emp.employee_code || 'EMP'}
                          </span>
                          <Link
                            to='/employees/$id'
                            params={{ id: emp.agent_id }}
                            className='font-medium text-foreground hover:underline'
                          >
                            {emp.name}
                          </Link>
                        </div>
                        <p className='text-xs text-muted-foreground'>{emp.job_title}</p>
                      </div>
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
                          className='border-border text-xs text-muted-foreground'
                        >
                          {sk.replace(/_/g, ' ')}
                        </Badge>
                      ))}
                    </div>
                  </TableCell>
                  <TableCell className='text-end font-mono text-sm text-foreground tabular-nums'>
                    {emp.assigned_today}
                  </TableCell>
                  <TableCell className='text-end font-mono text-sm text-foreground tabular-nums'>
                    {emp.resolved_today}
                  </TableCell>
                  <TableCell className='text-end font-mono text-sm text-foreground tabular-nums'>
                    {emp.open_unresolved}
                    {emp.follow_up_count > 0 && (
                      <span className='ms-1 text-xs text-muted-foreground'>
                        ({emp.follow_up_count})
                      </span>
                    )}
                  </TableCell>
                  <TableCell className='text-end font-mono text-xs text-foreground tabular-nums'>
                    {emp.avg_attempts_to_resolve !== null ? `${emp.avg_attempts_to_resolve}x` : '-'}
                  </TableCell>
                  <TableCell className='text-end font-mono text-xs text-foreground tabular-nums'>
                    {formatResponseSpeed(emp.avg_response_seconds, locale)}
                  </TableCell>
                  <TableCell className='text-end font-mono text-xs text-foreground tabular-nums'>
                    {formatPct(emp.delay_rate)}
                  </TableCell>
                  <TableCell className='text-end'>
                    <GradeTag grade={emp.rating_grade} score={emp.performance_score} />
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
