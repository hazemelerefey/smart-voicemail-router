import { useCallback, useEffect, useState } from 'react'
import { Link } from '@tanstack/react-router'
import {
  Activity,
  AlertTriangle,
  BookOpen,
  CalendarClock,
  CheckCheck,
  CheckCircle2,
  Clock,
  Cpu,
  Database,
  ExternalLink,
  GitBranch,
  Layers,
  Loader2,
  Lock,
  PhoneCall,
  Radar,
  Search,
  ShieldCheck,
  Sparkles,
  Volume2,
} from 'lucide-react'
import { toast } from 'sonner'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { api } from '@/lib/api'
import { labelForCategory, labelForStatus, type Locale } from '@/lib/i18n'
import { formatUtcTimestamp } from '@/lib/taxonomy'
import type {
  AgentMemoryStatsResponse,
  AssistantNotificationItem,
  CallbackReportItem,
  SolutionMemoryItem,
} from '@/lib/types'

interface RoutinesViewProps {
  locale: Locale
  isSupervisor: boolean
  notifications: AssistantNotificationItem[]
  busy: boolean
  onGenerateBriefing: () => void
  onRunSweep: () => void
  onMarkRead: (notif: AssistantNotificationItem) => void
  onMarkAllRead: () => void
}

export function RoutinesView({
  locale,
  isSupervisor,
  notifications,
  busy,
  onGenerateBriefing,
  onRunSweep,
  onMarkRead,
  onMarkAllRead,
}: RoutinesViewProps) {
  const L = (en: string, ar: string) => (locale === 'ar' ? ar : en)

  const monitors = [
    {
      title: L('SLA Urgency Watch', 'مراقبة التذاكر الحرجة'),
      desc: L(
        'Flags aging high/critical callbacks before they breach SLA targets.',
        'ينبه قبل تجاوز التذاكر العاجلة والحرجة للحد الزمني المسموح.'
      ),
      cadence: L('Every 60s', 'كل 60 ثانية'),
      active: true,
    },
    {
      title: L('Follow-Up Retry Coach', 'متابعة المكالمات غير المنتهية'),
      desc: L(
        'Refreshes retry playbooks and reminds owners when follow-up calls stay idle.',
        'يحدث خطة المحاولة التالية وينبه المسؤول عند تأخر معاودة الاتصال.'
      ),
      cadence: L('Every 60s', 'كل 60 ثانية'),
      active: true,
    },
    {
      title: L('Skill Learned Broadcast', 'إشعار الدروس المتعلمة'),
      desc: L(
        'Dispatches new playbooks & failure anti-patterns immediately after call learning.',
        'يرسل تنبيها فوريا فور استخلاص درس جديد من المكالمات المسجلة.'
      ),
      cadence: L('Event-driven', 'فوري بعد المكالمة'),
      active: true,
    },
    {
      title: isSupervisor
        ? L('Category Spike & Load Guard', 'مراقبة ارتفاع الشكاوى والضغط')
        : L('Daily Shift Briefing', 'الملخص اليومي الشخصي'),
      desc: isSupervisor
        ? L(
            'Detects complaint spikes by category and flags overloaded specialist queues.',
            'يكتشف أي ارتفاع مفاجئ في نوع شكوى أو ضغط زائد على الموظفين.'
          )
        : L(
            'Summarizes your ready queue, follow-ups, solved count, and new KB lessons.',
            'يلخص قائمة تذاكرك وحالات المتابعة والحلول المتاحة لك يوميا.'
          ),
      cadence: isSupervisor ? L('Continuous', 'مستمر 24/7') : L('Daily + on demand', 'يومي + عند الطلب'),
      active: true,
    },
  ]

  return (
    <div className='mx-auto w-full max-w-4xl space-y-6 px-6 py-8'>
      <div className='flex flex-wrap items-start justify-between gap-4'>
        <div>
          <h2 className='text-xl font-semibold tracking-tight'>
            {L('Alerts & Daily Briefings', 'التنبيهات والملخصات اليومية')}
          </h2>
          <p className='mt-1 max-w-prose text-sm text-muted-foreground'>
            {L(
              'Continuous checks watching urgent callback deadlines and daily team summaries.',
              'متابعة مستمرة لمواعيد معاودة الاتصال والتقارير اليومية.'
            )}
          </p>
        </div>
        <div className='flex flex-wrap items-center gap-2'>
          <Button type='button' variant='outline' size='sm' disabled={busy} onClick={onGenerateBriefing}>
            <CalendarClock className='size-3.5' />
            {L('Generate Briefing', 'إنشاء ملخص اليوم')}
          </Button>
          {isSupervisor && (
            <Button type='button' size='sm' disabled={busy} onClick={onRunSweep}>
              <Radar className={`size-3.5 ${busy ? 'animate-spin' : ''}`} />
              {L('Run Scan Now', 'فحص النظام الآن')}
            </Button>
          )}
        </div>
      </div>

      <div className='grid grid-cols-1 gap-3 sm:grid-cols-2'>
        {monitors.map((m, idx) => (
          <div key={idx} className='rounded-xl border border-border/70 bg-card/60 p-4 space-y-2'>
            <div className='flex items-center justify-between gap-2'>
              <span className='text-sm font-medium'>{m.title}</span>
              <Badge variant='secondary' className='gap-1.5 text-xs'>
                <span className='size-1.5 rounded-full bg-status-success' />
                {m.cadence}
              </Badge>
            </div>
            <p className='text-xs leading-relaxed text-muted-foreground'>{m.desc}</p>
          </div>
        ))}
      </div>

      <div className='space-y-3'>
        <div className='flex items-center justify-between gap-2'>
          <h3 className='text-sm font-medium'>
            {L('Recent Proactive Alerts', 'آخر التنبيهات الاستباقية')} ({notifications.length})
          </h3>
          {notifications.some((n) => !n.is_read) && (
            <Button type='button' variant='ghost' size='sm' className='h-7 text-xs' onClick={onMarkAllRead}>
              <CheckCheck className='size-3.5' />
              {L('Mark all read', 'تحديد الكل كمقروء')}
            </Button>
          )}
        </div>

        {notifications.length === 0 ? (
          <div className='rounded-xl border border-dashed p-8 text-center text-sm text-muted-foreground'>
            {L(
              'No alerts logged yet. Generate a daily briefing or wait for the next 60s sweep.',
              'لا توجد تنبيهات مسجلة بعد. يمكنك إنشاء الملخص اليومي الآن.'
            )}
          </div>
        ) : (
          <div className='space-y-2'>
            {notifications.map((n) => (
              <div
                key={n.id}
                className={`rounded-xl border border-border p-3.5 transition-colors motion-reduce:transition-none ${
                  n.is_read ? 'opacity-80' : 'bg-surface-1'
                }`}
              >
                <div className='flex flex-wrap items-center justify-between gap-2'>
                  <button
                    type='button'
                    onClick={() => onMarkRead(n)}
                    className='flex items-center gap-2 text-start text-sm font-medium hover:underline'
                    dir='auto'
                  >
                    <Badge variant='secondary' className='text-xs'>
                      {n.category.replace(/_/g, ' ')}
                    </Badge>
                    <span>{n.title}</span>
                  </button>
                  <span className='font-mono text-xs tabular-nums text-muted-foreground'>
                    {formatUtcTimestamp(n.created_at, locale)}
                  </span>
                </div>
                <p className='mt-1.5 max-w-prose text-xs leading-relaxed text-muted-foreground whitespace-pre-wrap' dir='auto'>
                  {n.body}
                </p>
                {n.ticket_id && (
                  <div className='mt-2'>
                    <Link
                      to='/tickets/$id'
                      params={{ id: n.ticket_id }}
                      className='inline-flex items-center gap-1 text-xs font-medium text-brand-accent hover:underline'
                    >
                      {L('Open Case', 'عرض الحالة')} #{n.ticket_id.slice(0, 4).toUpperCase()}
                      <ExternalLink className='size-3.5' />
                    </Link>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

export function SkillsView({ locale }: { locale: Locale }) {
  const L = (en: string, ar: string) => (locale === 'ar' ? ar : en)
  const [items, setItems] = useState<SolutionMemoryItem[]>([])
  const [loading, setLoading] = useState(true)
  const [query, setQuery] = useState('')
  const [typeFilter, setTypeFilter] = useState<'all' | 'solved_playbook' | 'failure_antipattern'>('all')

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api.listSolutionKnowledge({
        memory_type: typeFilter === 'all' ? undefined : typeFilter,
        q: query.trim() || undefined,
        limit: 50,
      })
      setItems(res.items)
    } catch (err) {
      toast.error(err instanceof Error ? err.message : L('Failed to load skills', 'تعذر تحميل المهارات'))
    } finally {
      setLoading(false)
    }
  }, [typeFilter, query])

  useEffect(() => {
    void load()
  }, [load])

  return (
    <div className='mx-auto w-full max-w-4xl space-y-6 px-6 py-8'>
      <div className='flex flex-wrap items-end justify-between gap-4'>
        <div>
          <h2 className='text-xl font-semibold tracking-tight'>
            {L('Learned Skills & Anti-Patterns', 'المهارات المتعلمة ودروس تجنب الفشل')}
          </h2>
          <p className='mt-1 text-sm text-muted-foreground'>
            {L(
              'Self-improving playbooks distilled from recorded specialist callbacks via pgvector semantic memory.',
              'دروس وحلول مجربة يتم استخلاصها تلقائيا من مكالمات الموظفين الناجحة والفاشلة.'
            )}
          </p>
        </div>

        <div className='flex flex-wrap items-center gap-2'>
          <div className='relative w-56'>
            <Search className='absolute start-2.5 top-2.5 size-3.5 text-muted-foreground' />
            <Input
              aria-label={L('Search learned skills', 'ابحث في المهارات')}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={L('Search skills...', 'ابحث في المهارات...')}
              className='h-8 ps-8 text-xs'
            />
          </div>
          {(['all', 'solved_playbook', 'failure_antipattern'] as const).map((tp) => (
            <Button
              key={tp}
              type='button'
              size='sm'
              variant={typeFilter === tp ? 'default' : 'outline'}
              className='h-8 text-xs'
              onClick={() => setTypeFilter(tp)}
            >
              {tp === 'all'
                ? L('All', 'الكل')
                : tp === 'solved_playbook'
                  ? L('Solved Playbooks', 'حلول ناجحة')
                  : L('Avoid Lessons', 'تجنب الفشل')}
            </Button>
          ))}
        </div>
      </div>

      {loading ? (
        <div className='flex items-center justify-center gap-2 py-14 text-sm text-muted-foreground'>
          <Loader2 className='size-4 animate-spin' />
          {L('Loading learned skills...', 'جاري تحميل المهارات...')}
        </div>
      ) : items.length === 0 ? (
        <div className='rounded-xl border border-dashed p-10 text-center text-sm text-muted-foreground'>
          {L(
            'No learned skills stored yet. Record and finish a specialist callback call to teach the copilot.',
            'لا توجد مهارات متعلمة بعد. قم بتسجيل مكالمة وإنهائها ليبدأ الوكيل بالتعلم تلقائيا.'
          )}
        </div>
      ) : (
        <div className='grid grid-cols-1 gap-4 md:grid-cols-2'>
          {items.map((item) => {
            const isSolved = item.memory_type === 'solved_playbook'
            return (
              <div
                key={item.id}
                className='flex flex-col justify-between space-y-3 rounded-xl border border-border/70 bg-card/70 p-4'
              >
                <div className='space-y-2'>
                  <div className='flex flex-wrap items-center justify-between gap-2'>
                    <Badge
                      variant={isSolved ? 'default' : 'secondary'}
                      className={
                        isSolved
                          ? 'bg-emerald-600 text-white hover:bg-emerald-600'
                          : 'bg-amber-500/15 text-amber-700 dark:text-amber-300'
                      }
                    >
                      {isSolved ? L('Solved Playbook', 'حل ناجح') : L('Failure Anti-Pattern', 'درس لتجنب الفشل')}
                    </Badge>
                    <span className='text-xs text-muted-foreground'>
                      {labelForCategory(item.complaint_category, locale)} · {item.support_count}x
                    </span>
                  </div>

                  <div className='text-sm font-semibold leading-snug' dir='auto'>
                    {item.problem_signature}
                  </div>
                  <p className='text-xs leading-relaxed text-muted-foreground' dir='auto'>
                    {isSolved ? item.root_cause : item.what_to_avoid || item.failure_reason}
                  </p>

                  {isSolved && item.resolution_steps.length > 0 && (
                    <div className='space-y-1 rounded-lg bg-muted/40 p-2.5 text-xs'>
                      {item.resolution_steps.slice(0, 3).map((st, idx) => (
                        <div key={idx} className='flex items-start gap-2'>
                          <span className='font-semibold text-emerald-600 dark:text-emerald-400'>{idx + 1}.</span>
                          <span dir='auto'>{st}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className='flex items-center justify-between border-t border-border/60 pt-2.5 text-xs'>
                  <Link
                    to='/tickets/$id'
                    params={{ id: item.source_ticket_id }}
                    className='inline-flex items-center gap-1 font-medium text-primary hover:underline'
                  >
                    {L('Source Ticket', 'التذكرة الأصلية')} #{item.source_ticket_id.slice(0, 8)}
                    <ExternalLink className='size-3' />
                  </Link>
                  <span className='font-mono text-muted-foreground'>
                    {Math.round(item.confidence_score * 100)}%
                  </span>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

export function ToolsView({ locale, isSupervisor }: { locale: Locale; isSupervisor: boolean }) {
  const L = (en: string, ar: string) => (locale === 'ar' ? ar : en)

  const tools = [
    {
      name: 'trace_ticket_e2e',
      icon: GitBranch,
      scope: isSupervisor
        ? L('Org-wide read-only', 'قراءة شاملة للمؤسسة')
        : L('Assigned tickets only', 'التذاكر المسندة لك فقط'),
      desc: L(
        'Traces a ticket from original voicemail upload, classification, and routing through every callback attempt and learned lesson.',
        'يتتبع التذكرة بالكامل من استلام الرسالة الصوتية والتوجيه وحتى مكالمات المتابعة والدروس المستفادة.'
      ),
    },
    {
      name: 'get_callback_call_details',
      icon: PhoneCall,
      scope: isSupervisor
        ? L('Org-wide read-only', 'قراءة شاملة للمؤسسة')
        : L('Assigned calls only', 'مكالماتك المسندة فقط'),
      desc: L(
        'Inspects speaker-diarized call transcripts (Specialist vs Customer turns), notes, and generated call reports.',
        'يعرض نص المكالمة المفصول حسب المتحدث وملاحظات الأخصائي وتقرير المكالمة.'
      ),
    },
    {
      name: 'search_solution_knowledge',
      icon: Database,
      scope: L('Shared org playbooks (HNSW)', 'قاعدة المعرفة التشاركية'),
      desc: L(
        'Queries pgvector cosine similarity across 1024-d bge-m3 embeddings to retrieve proven fixes and anti-patterns.',
        'يبحث دلاليا عبر متجهات bge-m3 عن أنجح الحلول السابقة والتحذيرات ذات الصلة.'
      ),
    },
    {
      name: 'get_workload_pulse',
      icon: Activity,
      scope: isSupervisor
        ? L('Full team metrics', 'مؤشرات الفريق بالكامل')
        : L('Personal queue metrics', 'مؤشرات قائمة عملك'),
      desc: L(
        'Reads real-time open urgent counts, follow-up backlog, resolution throughput, and agent capacity.',
        'يرصد أعداد الحالات الحرجة والمعلقة والمنجزة وضغط العمل الحالي لحظيا.'
      ),
    },
  ]

  return (
    <div className='mx-auto w-full max-w-4xl space-y-6 px-6 py-8'>
      <div className='flex flex-wrap items-start justify-between gap-4'>
        <div>
          <h2 className='text-xl font-semibold tracking-tight'>
            {L('Read-Only Tools & Local AI Runtime', 'الأدوات المسموحة والخصوصية المحلية')}
          </h2>
          <p className='mt-1 text-sm text-muted-foreground'>
            {L(
              'The copilot runs strictly locally with read-only database tools and role-based access enforcement.',
              'يعمل المساعد محليا بالكامل بأدوات قراءة فقط وتطبيق صارم لصلاحيات كل دور.'
            )}
          </p>
        </div>
        <Badge variant='secondary' className='gap-1.5 px-2.5 py-1 text-xs'>
          <Lock className='size-3.5 text-emerald-500' />
          {L('Read-Only Sandbox', 'صلاحية قراءة فقط')}
        </Badge>
      </div>

      <div className='grid grid-cols-1 gap-3 sm:grid-cols-2'>
        {tools.map((t) => {
          const Icon = t.icon
          return (
            <div key={t.name} className='space-y-2 rounded-xl border border-border/70 bg-card/60 p-4'>
              <div className='flex items-center justify-between gap-2'>
                <span className='flex items-center gap-2 text-xs font-medium'>
                  <Icon className='size-4 text-brand-accent' />
                  {t.name}
                </span>
                <Badge variant='outline' className='text-xs'>
                  {t.scope}
                </Badge>
              </div>
              <p className='text-xs leading-relaxed text-muted-foreground'>{t.desc}</p>
            </div>
          )
        })}
      </div>

      <div className='space-y-2 rounded-xl border border-border bg-surface-1 p-4'>
        <div className='flex items-center gap-2 text-sm font-medium'>
          <Cpu className='size-4 text-brand-accent' />
          <span>{L('Private On-Premises Processing', 'معالجة محلية آمنة داخل الشبكة')}</span>
        </div>
        <p className='max-w-prose text-xs leading-relaxed text-muted-foreground'>
          {L(
            'All call transcripts, case guides, and assistant replies are processed privately inside your local care server.',
            'تتم معالجة جميع التسجيلات والنصوص وإجابات المساعد محليا بالكامل داخل خادم مركز الخدمة دون إرسالها للخارج.'
          )}
        </p>
      </div>
    </div>
  )
}

export function MemoryView({
  locale,
  isSupervisor,
  playbooksCount,
  antipatternsCount,
}: {
  locale: Locale
  isSupervisor: boolean
  playbooksCount: number
  antipatternsCount: number
}) {
  const L = (en: string, ar: string) => (locale === 'ar' ? ar : en)
  const [stats, setStats] = useState<AgentMemoryStatsResponse | null>(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (!isSupervisor) return
    let active = true
    setLoading(true)
    api
      .getAgentMemoryStats()
      .then((res) => {
        if (active) setStats(res)
      })
      .catch(() => {
        // Ignore if stats endpoint unavailable
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [isSupervisor])

  return (
    <div className='mx-auto w-full max-w-4xl space-y-6 px-6 py-8'>
      <div>
        <h2 className='text-xl font-semibold tracking-tight'>
          {L('Self-Improving Memory Architecture', 'طبقات الذاكرة والتعلم الذاتي')}
        </h2>
        <p className='mt-1 text-sm text-muted-foreground'>
          {L(
            'Multi-layer memory combining live session briefs, post-call vector lessons, and operational rules.',
            'بنية ذاكرة متعددة الطبقات تربط ملخصات التذاكر الفورية بدروس المكالمات والقواعد الإجرائية.'
          )}
        </p>
      </div>

      <div className='grid grid-cols-1 gap-3 sm:grid-cols-3'>
        <div className='rounded-xl border border-border/70 bg-card/70 p-4 space-y-1'>
          <div className='flex items-center gap-2 text-xs text-muted-foreground'>
            <Sparkles className='size-3.5 text-emerald-500' />
            <span>{L('Solved Playbooks', 'حلول ناجحة محفوظة')}</span>
          </div>
          <div className='text-2xl font-semibold tabular-nums'>{playbooksCount}</div>
        </div>
        <div className='rounded-xl border border-border/70 bg-card/70 p-4 space-y-1'>
          <div className='flex items-center gap-2 text-xs text-muted-foreground'>
            <AlertTriangle className='size-3.5 text-amber-500' />
            <span>{L('Failure Anti-Patterns', 'أنماط فشل متجنبة')}</span>
          </div>
          <div className='text-2xl font-semibold tabular-nums'>{antipatternsCount}</div>
        </div>
        <div className='rounded-xl border border-border bg-surface-1 p-4 space-y-1'>
          <div className='flex items-center gap-2 text-xs text-muted-foreground'>
            <Layers className='size-3.5 text-brand-accent' />
            <span>{L('Learned Solution Base', 'قاعدة الحلول المحفوظة')}</span>
          </div>
          <div className='pt-1 text-sm font-semibold'>{L('Active Local Archive', 'أرشيف الحلول النشط')}</div>
        </div>
      </div>

      {isSupervisor ? (
        loading ? (
          <div className='flex items-center gap-2 py-6 text-sm text-muted-foreground'>
            <Loader2 className='size-4 animate-spin' />
            {L('Loading 4-Layer VoiceGate telemetry...', 'جاري تحميل إحصائيات الذاكرة...')}
          </div>
        ) : stats ? (
          <div className='space-y-4'>
            <div className='grid grid-cols-2 gap-3 sm:grid-cols-4'>
              <div className='rounded-xl border border-border/60 bg-card/50 p-3.5'>
                <div className='text-xs text-muted-foreground'>{L('Episodic Memory', 'الذاكرة العرضية')}</div>
                <div className='mt-1 text-xl font-semibold tabular-nums'>{stats.episodic_total}</div>
              </div>
              <div className='rounded-xl border border-border/60 bg-card/50 p-3.5'>
                <div className='text-xs text-muted-foreground'>{L('Semantic Rules', 'القواعد الدلالية')}</div>
                <div className='mt-1 text-xl font-semibold tabular-nums'>{stats.semantic_entries_count}</div>
              </div>
              <div className='rounded-xl border border-border/60 bg-card/50 p-3.5'>
                <div className='text-xs text-muted-foreground'>{L('Procedural Rules', 'القواعد الإجرائية')}</div>
                <div className='mt-1 text-xl font-semibold tabular-nums'>{stats.procedural_rules_active_count}</div>
              </div>
              <div className='rounded-xl border border-border/60 bg-card/50 p-3.5'>
                <div className='text-xs text-muted-foreground'>{L('Training Feedback', 'عينات التحسين')}</div>
                <div className='mt-1 text-xl font-semibold tabular-nums'>{stats.training_feedback_total}</div>
              </div>
            </div>

            {stats.recent_procedural_lessons.length > 0 && (
              <div className='space-y-2'>
                <div className='text-sm font-semibold'>
                  {L('Recent Procedural Reflections', 'أحدث الدروس الإجرائية المستخلصة')}
                </div>
                <div className='space-y-2'>
                  {stats.recent_procedural_lessons.slice(0, 6).map((rule) => (
                    <div key={rule.id} className='rounded-xl border border-border/60 bg-card/50 p-3 text-xs'>
                      <div className='flex items-center justify-between gap-2 font-medium'>
                        <span>{rule.trigger_pattern}</span>
                        <span className='text-muted-foreground'>
                          {rule.source} · {rule.support_count}x
                        </span>
                      </div>
                      <p className='mt-1 text-muted-foreground' dir='auto'>
                        {rule.instruction}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        ) : null
      ) : (
        <div className='rounded-xl border border-border/70 bg-card/50 p-4 flex items-start gap-3 text-xs text-muted-foreground'>
          <ShieldCheck className='mt-0.5 size-4 shrink-0 text-emerald-500' />
          <p className='max-w-prose leading-relaxed'>
            {L(
              'Specialist view displays shared solution playbooks and anti-patterns relevant to callbacks. System-wide classification memory calibration metrics are restricted to Supervisors & Admins.',
              'تعرض هذه المساحة الحلول المتعلمة ودروس تجنب الأخطاء الخاصة بمكالمات المتابعة، بينما تقتصر إحصائيات معايرة النماذج على المشرفين.'
            )}
          </p>
        </div>
      )}
    </div>
  )
}

export function LibraryView({ locale }: { locale: Locale }) {
  const L = (en: string, ar: string) => (locale === 'ar' ? ar : en)
  const [tab, setTab] = useState<'resolved' | 'follow_up'>('resolved')
  const [query, setQuery] = useState('')
  const [items, setItems] = useState<CallbackReportItem[]>([])
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const fn = tab === 'resolved' ? api.listResolvedReports : api.listFollowUpReports
      const res = await fn({ q: query.trim() || undefined, limit: 40 })
      setItems(res.items)
    } catch (err) {
      toast.error(err instanceof Error ? err.message : L('Failed to load archive', 'تعذر تحميل الأرشيف'))
    } finally {
      setLoading(false)
    }
  }, [tab, query])

  useEffect(() => {
    void load()
  }, [load])

  return (
    <div className='mx-auto w-full max-w-4xl space-y-6 px-6 py-8'>
      <div className='flex flex-wrap items-end justify-between gap-4'>
        <div>
          <h2 className='text-xl font-semibold tracking-tight'>
            {L('Callback Archive & Outcome Library', 'أرشيف المكالمات وتقارير المتابعة')}
          </h2>
          <p className='mt-1 text-sm text-muted-foreground'>
            {L(
              'Searchable library of recorded resolved calls and open follow-up investigations.',
              'سجل متكامل للمكالمات المحلولة وحالات المتابعة المسجلة بالصوت والنص.'
            )}
          </p>
        </div>

        <div className='flex flex-wrap items-center gap-2'>
          <div className='relative w-52'>
            <Search className='pointer-events-none absolute start-2.5 top-2.5 size-3.5 text-muted-foreground' />
            <Input
              aria-label={L('Search call archive', 'بحث في أرشيف المكالمات')}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={L('Search summaries', 'ابحث في التقارير')}
              className='h-8 ps-8 text-xs'
            />
          </div>
          <Button
            type='button'
            size='sm'
            variant={tab === 'resolved' ? 'default' : 'outline'}
            className='h-8 gap-1.5 text-xs'
            onClick={() => setTab('resolved')}
          >
            <CheckCircle2 className='size-3.5' />
            {L('Resolved', 'المحلولة')}
          </Button>
          <Button
            type='button'
            size='sm'
            variant={tab === 'follow_up' ? 'default' : 'outline'}
            className='h-8 gap-1.5 text-xs'
            onClick={() => setTab('follow_up')}
          >
            <Clock className='size-3.5' />
            {L('Follow-Up', 'المتابعة')}
          </Button>
        </div>
      </div>

      {loading ? (
        <div className='flex items-center justify-center gap-2 py-14 text-sm text-muted-foreground'>
          <Loader2 className='size-4 animate-spin' />
          {L('Loading call reports...', 'جاري تحميل التقارير...')}
        </div>
      ) : items.length === 0 ? (
        <div className='rounded-xl border border-dashed p-10 text-start text-sm text-muted-foreground'>
          {tab === 'resolved'
            ? L('No resolved callback recordings found yet.', 'لا توجد مكالمات محلولة مسجلة بعد.')
            : L('No cases currently awaiting follow-up.', 'لا توجد حالات قيد المتابعة حاليا.')}
        </div>
      ) : (
        <div className='space-y-3'>
          {items.map((rep) => (
            <div
              key={rep.call_id}
              className='rounded-xl border border-border/70 bg-card/70 p-4 space-y-2'
            >
              <div className='flex flex-wrap items-center justify-between gap-2'>
                <div className='flex flex-wrap items-center gap-2 text-xs'>
                  <Badge variant='secondary'>{labelForCategory(rep.problem_category, locale)}</Badge>
                  <Badge variant='outline'>{labelForStatus(rep.ticket_status, locale)}</Badge>
                  <span className='text-muted-foreground'>
                    {L('Attempt', 'محاولة')} #{rep.attempt_number}
                  </span>
                  {rep.learned_memory_id && (
                    <Badge variant='secondary' className='gap-1 bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'>
                      <BookOpen className='size-3' />
                      {L('Skill Learned', 'تم التعلم')}
                    </Badge>
                  )}
                </div>
                <span className='font-mono text-xs tabular-nums text-muted-foreground'>
                  {formatUtcTimestamp(rep.created_at, locale)}
                </span>
              </div>

              <p className='text-sm font-medium' dir='auto'>
                {rep.call_summary}
              </p>
              {(rep.resolution_summary || rep.next_action) && (
                <p className='text-xs text-muted-foreground' dir='auto'>
                  {rep.resolution_summary || rep.next_action}
                </p>
              )}

              <div className='flex flex-wrap items-center justify-between gap-2 border-t border-border/60 pt-2 text-xs'>
                <Link
                  to='/tickets/$id'
                  params={{ id: rep.ticket_id }}
                  className='inline-flex items-center gap-1 font-medium text-primary hover:underline'
                >
                  {L('Open Ticket', 'فتح التذكرة')} #{rep.ticket_id.slice(0, 8)}
                  <ExternalLink className='size-3' />
                </Link>
                {rep.audio_url && (
                  <a
                    href={api.callbackAudioUrl(rep.call_id)}
                    target='_blank'
                    rel='noreferrer'
                    className='inline-flex items-center gap-1 text-muted-foreground hover:text-foreground'
                  >
                    <Volume2 className='size-3.5' />
                    {L('Callback Audio', 'تسجيل المكالمة')}
                  </a>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
