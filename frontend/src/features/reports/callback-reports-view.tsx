import { useCallback, useEffect, useState } from 'react'
import { Link } from '@tanstack/react-router'
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  ExternalLink,
  RefreshCw,
  Search,
} from 'lucide-react'
import { useSvr } from '@/context/svr-provider'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Main } from '@/components/layout/main'
import { BucketText, PriorityScoreAvatar, SVR_TAG_BASE, TicketStatusText } from '@/components/svr/status-badges'
import { VoicemailAudioPlayer } from '@/components/svr/voicemail-audio-player'
import { api, apiUrl, ApiError } from '@/lib/api'
import { labelForCategory } from '@/lib/i18n'
import { COMPLAINT_CATEGORIES, formatUtcTimestamp } from '@/lib/taxonomy'
import type { CallbackReportItem } from '@/lib/types'

export function CallbackReportsView({ mode }: { mode: 'resolved' | 'follow_up' }) {
  const { user, locale, wsVersion } = useSvr()
  const isAr = locale === 'ar'
  const L = (en: string, ar: string) => (isAr ? ar : en)

  const [items, setItems] = useState<CallbackReportItem[]>([])
  const [total, setTotal] = useState(0)
  const [category, setCategory] = useState('all')
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    setError(null)
    try {
      const params = {
        category: category === 'all' ? undefined : category,
        q: search.trim() || undefined,
        limit: 50,
      }
      const res =
        mode === 'resolved'
          ? await api.listResolvedReports(params)
          : await api.listFollowUpReports(params)
      setItems(res.items)
      setTotal(res.total)
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : L('Failed to load callback reports.', 'تعذر تحميل تقارير المكالمات.'))
    } finally {
      setLoading(false)
    }
  }, [mode, category, search, isAr])

  useEffect(() => {
    void load()
  }, [load])

  useEffect(() => {
    if (wsVersion > 0) void load()
  }, [wsVersion, load])

  const title =
    mode === 'resolved'
      ? L('Resolved Customer Cases', 'الحالات المحلولة')
      : L('Follow-Up Cases', 'حالات قيد المتابعة')
  const subtitle =
    mode === 'resolved'
      ? L(
          'Solved cases, call attempts taken, and documented resolution summaries.',
          'الحالات التي تم حلها مع عدد المكالمات المستغرقة وملخص الحل.'
        )
      : L(
          'Cases needing another callback with documented next steps for the specialist.',
          'حالات لم تحل في المكالمة السابقة مع توضيح الخطوة القادمة للموظف.'
        )

  const isSpecialist = user?.role === 'agent'

  return (
    <Main>
      <div className='mb-6 flex flex-wrap items-center justify-between gap-3'>
        <div className='flex items-center gap-2.5'>
          {mode === 'resolved' ? (
            <CheckCircle2 className='size-6 text-muted-foreground' />
          ) : (
            <Clock className='size-6 text-muted-foreground' />
          )}
          <div>
            <h1 className='text-2xl font-semibold tracking-tight'>
              {title}{' '}
              <span className='font-mono text-base font-normal tabular-nums text-muted-foreground'>({total})</span>
            </h1>
            <p className='mt-0.5 max-w-prose text-sm text-muted-foreground'>{subtitle}</p>
          </div>
        </div>
        <Button variant='outline' size='sm' onClick={() => void load()} disabled={loading}>
          <RefreshCw className='size-4' />
          {L('Refresh', 'تحديث')}
        </Button>
      </div>

      {/* Filters */}
      <div className='mb-6 flex flex-wrap items-center gap-3'>
        <div className='relative min-w-[240px] flex-1'>
          <Search className='pointer-events-none absolute start-2.5 top-2.5 size-4 text-muted-foreground' />
          <Input
            aria-label={L('Search callback cases', 'بحث في تقارير المكالمات')}
            className='ps-8'
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={L('Search summary or next step', 'ابحث في ملخص المكالمة أو الخطوة القادمة')}
          />
        </div>
        <Select aria-label={L('Filter by issue type', 'تصفية حسب نوع الشكوى')} value={category} onValueChange={setCategory}>
          <SelectTrigger className='w-56' aria-label={L('Filter by issue type', 'تصفية حسب نوع الشكوى')}>
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value='all'>{L('All Issue Types', 'كل الأنواع')}</SelectItem>
            {COMPLAINT_CATEGORIES.map((cat) => (
              <SelectItem key={cat} value={cat}>
                {labelForCategory(cat, locale)}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {error && (
        <Alert variant='destructive' className='mb-4'>
          <AlertCircle className='size-4' />
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {loading ? (
        <p className='py-8 text-sm text-muted-foreground'>{L('Loading cases...', 'جاري التحميل...')}</p>
      ) : items.length === 0 ? (
        <Card>
          <CardContent className='py-12 text-center text-sm text-muted-foreground'>
            {mode === 'resolved'
              ? L('No resolved cases match your search.', 'لا توجد حالات محلولة مطابقة حاليا.')
              : L('No follow-up cases match your search.', 'لا توجد حالات متابعة مطابقة حاليا.')}
          </CardContent>
        </Card>
      ) : (
        <div className='grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3'>
          {items.map((item) => (
            <article
              key={item.call_id}
              className='flex min-h-[280px] flex-col justify-between gap-4 rounded-xl border border-border bg-card p-5'
            >
              <div className='space-y-3'>
                <div className='flex items-start justify-between gap-3'>
                  <div className='flex min-w-0 items-start gap-3'>
                    <PriorityScoreAvatar score={item.priority_score} bucket={item.queue_priority} size='md' />
                    <div className='min-w-0'>
                      <Link
                        to='/tickets/$id'
                        params={{ id: item.ticket_id }}
                        className='block truncate text-base font-medium hover:underline'
                      >
                        {labelForCategory(item.problem_category, locale)}
                      </Link>
                      <p className='mt-1 text-xs text-muted-foreground tabular-nums'>
                        <span className='font-mono'>#{item.ticket_id.slice(0, 4).toUpperCase()}</span>
                        {item.assigned_agent_name ? ` · ${item.assigned_agent_name}` : ''} ·{' '}
                        {formatUtcTimestamp(item.resolved_at || item.created_at, locale)}
                      </p>
                    </div>
                  </div>
                </div>

                <div className='flex flex-wrap items-center gap-1.5'>
                  <Badge variant='secondary' className='font-mono text-xs tabular-nums'>
                    {mode === 'resolved'
                      ? L(`Solved in ${item.attempt_number} calls`, `حل في ${item.attempt_number} مكالمة`)
                      : L(`Attempt #${item.attempt_number}`, `محاولة #${item.attempt_number}`)}
                  </Badge>
                  <TicketStatusText status={item.ticket_status} locale={locale} />
                  <BucketText bucket={item.queue_priority} locale={locale} />
                </div>

                <p className='line-clamp-3 max-w-prose text-sm leading-relaxed' dir='auto'>
                  {item.call_summary || item.voicemail_summary || '-'}
                </p>

                {item.resolution_summary && mode === 'resolved' && (
                  <p className='line-clamp-2 rounded-lg border border-border bg-surface-1 p-2.5 text-xs text-foreground' dir='auto'>
                    <span className={`${SVR_TAG_BASE} me-1.5 bg-[#00C853]`}>{L('Resolution', 'الحل')}</span>
                    {item.resolution_summary}
                  </p>
                )}
                {item.next_action && mode === 'follow_up' && (
                  <p className='line-clamp-2 rounded-lg border border-border bg-surface-1 p-2.5 text-xs text-foreground' dir='auto'>
                    <span className={`${SVR_TAG_BASE} me-1.5 bg-[#EF6C00]`}>{L('Next step', 'الخطوة القادمة')}</span>
                    {item.next_action}
                  </p>
                )}
              </div>

              <div className='space-y-3 border-t border-border pt-3'>
                {item.audio_url && <VoicemailAudioPlayer src={apiUrl(item.audio_url)} />}
                <div className='flex justify-end'>
                  <Button size='sm' variant='outline' asChild>
                    <Link
                      to='/tickets/$id'
                      params={{ id: item.ticket_id }}
                      search={mode === 'follow_up' && isSpecialist ? { autostart: '1' } : undefined}
                    >
                      <ExternalLink className='size-3.5' />
                      {mode === 'follow_up' && isSpecialist
                        ? L('Start Follow-Up Call', 'بدء مكالمة المتابعة')
                        : L('Open Case', 'عرض الحالة')}
                    </Link>
                  </Button>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </Main>
  )
}
