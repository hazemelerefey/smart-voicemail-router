import React, { useCallback, useEffect, useState } from 'react'
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Download,
  Mic,
  RefreshCw,
  Search,
} from 'lucide-react'
import { useSvr } from '@/context/svr-provider'
import { Alert, AlertDescription } from '@/components/ui/alert'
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
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Main } from '@/components/layout/main'
import { TicketSquareCard } from '@/components/svr/ticket-square-card'
import { VoicemailIntakeSheet } from '@/components/svr/voicemail-intake-sheet'
import { api, ApiError } from '@/lib/api'
import {
  UI_COPY,
  labelForBucket,
  labelForCategory,
  labelForStatus,
} from '@/lib/i18n'
import {
  COMPLAINT_CATEGORIES,
  QUEUE_BUCKETS,
  TICKET_STATUSES,
} from '@/lib/taxonomy'
import type { AgentResponse, TicketListResponse } from '@/lib/types'

export function CallbackQueuePage() {
  const { user, locale, wsVersion } = useSvr()
  const t = UI_COPY[locale]
  const isAr = locale === 'ar'
  const L = (en: string, ar: string) => (isAr ? ar : en)

  const [bucket, setBucket] = useState<string>('all')
  const [category, setCategory] = useState<string>('all')
  const [statusFilter, setStatusFilter] = useState<string>('all')
  const [agentId, setAgentId] = useState<string>('all')
  const [searchInput, setSearchInput] = useState<string>('')
  const [searchQuery, setSearchQuery] = useState<string>('')
  const [cursor, setCursor] = useState<string | null>(null)

  const [data, setData] = useState<TicketListResponse | null>(null)
  const [agents, setAgents] = useState<AgentResponse[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [intakeOpen, setIntakeOpen] = useState(false)

  const fetchQueue = useCallback(async () => {
    setError(null)
    try {
      const res = await api.listTickets({
        limit: 18,
        cursor: cursor || undefined,
        bucket: bucket === 'all' ? undefined : bucket,
        category: category === 'all' ? undefined : category,
        status: statusFilter === 'all' ? undefined : statusFilter,
        assigned_agent_id: agentId === 'all' ? undefined : agentId,
        q: searchQuery || undefined,
      })
      setData(res)
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : L('Failed to load cases.', 'تعذر تحميل الحالات.'))
    } finally {
      setLoading(false)
    }
  }, [bucket, category, statusFilter, agentId, searchQuery, cursor, isAr])

  useEffect(() => {
    setLoading(true)
    void fetchQueue()
  }, [fetchQueue])

  useEffect(() => {
    if (wsVersion > 0) void fetchQueue()
  }, [wsVersion, fetchQueue])

  useEffect(() => {
    api
      .listAgents()
      .then(setAgents)
      .catch((err) => console.warn('Failed to load specialists for filter:', err))
  }, [])

  const handleSearchSubmit = (ev: React.FormEvent) => {
    ev.preventDefault()
    setCursor(null)
    setSearchQuery(searchInput.trim())
  }

  const resetFilters = () => {
    setBucket('all')
    setCategory('all')
    setStatusFilter('all')
    setAgentId('all')
    setSearchInput('')
    setSearchQuery('')
    setCursor(null)
  }

  const counts = data?.counts_by_bucket || {}
  const totalAll = Object.values(counts).reduce((a, b) => a + b, 0)
  const hasFilters =
    bucket !== 'all' ||
    category !== 'all' ||
    statusFilter !== 'all' ||
    agentId !== 'all' ||
    Boolean(searchQuery)

  const handleExportCsv = () => {
    const items = data?.items ?? []
    if (items.length === 0) return
    const escapeCell = (val: unknown) => {
      const s = String(val ?? '').replace(/"/g, '""')
      return `"${s}"`
    }
    const headers = ['Case ID', 'Priority', 'Status', 'Issue Type', 'Specialist', 'Created At', 'Summary']
    const rows = items.map((tk) => [
      tk.id,
      tk.queue_priority ?? '',
      tk.status,
      labelForCategory(tk.complaint_category, locale),
      tk.assigned_agent_name ?? '',
      tk.created_at,
      tk.summary || tk.customer_request || '',
    ])
    const csv = '\uFEFF' + [headers, ...rows].map((r) => r.map(escapeCell).join(',')).join('\r\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `svr-cases-${new Date().toISOString().slice(0, 10)}.csv`
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  }

  return (
    <Main>
      <div className='mb-6 flex flex-wrap items-center justify-between gap-3'>
        <div>
          <h1 className='text-2xl font-semibold tracking-tight'>
            {user?.role === 'supervisor'
              ? L('Department Cases', 'حالات القسم')
              : L('Customer Cases', 'حالات العملاء')}
          </h1>
          <p className='mt-1 max-w-prose text-sm text-muted-foreground'>
            {L(
              'Active customer callbacks arranged urgent-first with live response timers.',
              'حالات معاودة الاتصال مرتبة حسب الأولوية مع مؤقت الاستجابة المباشر.'
            )}
          </p>
        </div>
        <div className='flex flex-wrap items-center gap-2'>
          <Button
            variant='outline'
            size='sm'
            onClick={handleExportCsv}
            disabled={loading || !(data?.items.length)}
          >
            <Download className='size-4' />
            <span>{L('Export CSV', 'تصدير CSV')}</span>
          </Button>
          <Button variant='outline' size='sm' onClick={() => void fetchQueue()} disabled={loading}>
            <RefreshCw className='size-4' />
            <span>{L('Refresh', 'تحديث')}</span>
          </Button>
          {user?.role === 'admin' && (
            <Button size='sm' onClick={() => setIntakeOpen(true)}>
              <Mic className='size-4' />
              <span>{t.intakeOpen}</span>
            </Button>
          )}
        </div>
      </div>

      {/* Priority Tabs */}
      <Tabs
        value={bucket}
        onValueChange={(val) => {
          setBucket(val)
          setCursor(null)
        }}
        className='mb-4'
      >
        <TabsList className='flex h-auto w-full flex-wrap justify-start gap-1 sm:w-fit'>
          <TabsTrigger value='all'>
            {t.allBuckets} ({totalAll})
          </TabsTrigger>
          {QUEUE_BUCKETS.map((b) => (
            <TabsTrigger key={b} value={b}>
              {labelForBucket(b, locale)} ({counts[b] ?? 0})
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>

      {/* Filters Toolbar */}
      <Card className='mb-6'>
        <CardContent className='pt-4'>
          <form onSubmit={handleSearchSubmit} className='flex flex-wrap items-end gap-3'>
            <div className='flex min-w-[220px] flex-1 gap-2'>
              <Input
                aria-label={t.searchPlaceholder}
                type='search'
                value={searchInput}
                onChange={(ev) => setSearchInput(ev.target.value)}
                placeholder={t.searchPlaceholder}
              />
              <Button type='submit' variant='outline' aria-label={L('Search', 'بحث')}>
                <Search className='size-4' />
              </Button>
            </div>

            <Select
              aria-label={t.filterCategory}
              value={category}
              onValueChange={(val) => {
                setCategory(val)
                setCursor(null)
              }}
            >
              <SelectTrigger className='w-full sm:w-52' aria-label={t.filterCategory}>
                <span className='flex items-center gap-1 truncate'>
                  <span className='text-muted-foreground'>{t.filterCategory}:</span>
                  <SelectValue placeholder={t.allOption} />
                </span>
              </SelectTrigger>
              <SelectContent>
                <SelectItem value='all'>{t.allOption}</SelectItem>
                {COMPLAINT_CATEGORIES.map((c) => (
                  <SelectItem key={c} value={c}>
                    {labelForCategory(c, locale)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            <Select
              aria-label={t.filterStatus}
              value={statusFilter}
              onValueChange={(val) => {
                setStatusFilter(val)
                setCursor(null)
              }}
            >
              <SelectTrigger className='w-full sm:w-44' aria-label={t.filterStatus}>
                <span className='flex items-center gap-1 truncate'>
                  <span className='text-muted-foreground'>{t.filterStatus}:</span>
                  <SelectValue placeholder={t.allOption} />
                </span>
              </SelectTrigger>
              <SelectContent>
                <SelectItem value='all'>{t.allOption}</SelectItem>
                {TICKET_STATUSES.map((s) => (
                  <SelectItem key={s} value={s}>
                    {labelForStatus(s, locale)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            <Select
              aria-label={t.filterAgent}
              value={agentId}
              onValueChange={(val) => {
                setAgentId(val)
                setCursor(null)
              }}
            >
              <SelectTrigger className='w-full sm:w-52' aria-label={t.filterAgent}>
                <span className='flex items-center gap-1 truncate'>
                  <span className='text-muted-foreground'>{t.filterAgent}:</span>
                  <SelectValue placeholder={t.allOption} />
                </span>
              </SelectTrigger>
              <SelectContent>
                <SelectItem value='all'>{t.allOption}</SelectItem>
                <SelectItem value='unassigned'>{t.unassignedOption}</SelectItem>
                {agents.map((a) => (
                  <SelectItem key={a.id} value={a.id}>
                    {a.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            {hasFilters && (
              <Button type='button' variant='ghost' onClick={resetFilters}>
                {L('Clear', 'مسح')}
              </Button>
            )}
          </form>
        </CardContent>
      </Card>

      {error && (
        <Alert variant='destructive' className='mb-4'>
          <AlertCircle className='size-4' />
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {loading && !data ? (
        <p className='py-8 text-sm text-muted-foreground'>{t.loading}</p>
      ) : !data || data.items.length === 0 ? (
        <Card>
          <CardContent className='flex flex-col items-center justify-center gap-3 py-12 text-center'>
            <p className='text-sm text-muted-foreground'>{t.noTickets}</p>
            {user?.role === 'admin' && (
              <Button variant='outline' onClick={() => setIntakeOpen(true)}>
                <Mic className='size-4' />
                {t.intakeOpen}
              </Button>
            )}
          </CardContent>
        </Card>
      ) : (
        <>
          <div className='grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3'>
            {data.items.map((ticket) => (
              <TicketSquareCard
                key={ticket.id}
                ticket={ticket}
                locale={locale}
                role={user?.role ?? 'supervisor'}
              />
            ))}
          </div>

          <div className='mt-6 flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground'>
            <span className='tabular-nums'>
              {isAr
                ? `عرض ${data.items.length} من أصل ${data.total} حالة`
                : `Showing ${data.items.length} of ${data.total} cases`}
            </span>
            <div className='flex items-center gap-2'>
              <Button
                variant='outline'
                size='sm'
                disabled={!data.prev_cursor}
                onClick={() => setCursor(data.prev_cursor)}
              >
                <ArrowLeft className='size-4 rtl:rotate-180' />
                {t.previous}
              </Button>
              <Button
                variant='outline'
                size='sm'
                disabled={!data.next_cursor}
                onClick={() => setCursor(data.next_cursor)}
              >
                {t.next}
                <ArrowRight className='size-4 rtl:rotate-180' />
              </Button>
            </div>
          </div>
        </>
      )}

      <VoicemailIntakeSheet
        open={intakeOpen}
        locale={locale}
        onOpenChange={setIntakeOpen}
        onSubmitted={() => {
          setCursor(null)
          void fetchQueue()
        }}
      />
    </Main>
  )
}
