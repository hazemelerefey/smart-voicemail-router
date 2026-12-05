import { useCallback, useEffect, useState } from 'react'
import { AlertCircle, RefreshCw } from 'lucide-react'
import { useSvr } from '@/context/svr-provider'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Main } from '@/components/layout/main'
import { TicketSquareCard } from '@/components/svr/ticket-square-card'
import { api, ApiError } from '@/lib/api'
import { UI_COPY } from '@/lib/i18n'
import type { TicketSummary } from '@/lib/types'

export function MyTicketsPage() {
  const { user, locale, wsVersion } = useSvr()
  const t = UI_COPY[locale]
  const isAr = locale === 'ar'
  const L = (en: string, ar: string) => (isAr ? ar : en)

  const [tickets, setTickets] = useState<TicketSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    setError(null)
    try {
      const res = await api.listTickets({ limit: 60 })
      setTickets(res.items)
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : L('Failed to load your cases.', 'تعذر تحميل حالاتك.'))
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

  return (
    <Main>
      <div className='mb-6 flex flex-wrap items-center justify-between gap-3'>
        <div>
          <h1 className='text-2xl font-semibold tracking-tight'>
            {L('My Assigned Cases', 'حالات العملاء المخصصة لي')}
          </h1>
          <p className='mt-1 text-sm text-muted-foreground'>
            {user?.full_name} · {L('Ordered urgent-first by callback deadline', 'مرتبة حسب الأولوية ومهلة معاودة الاتصال')}
          </p>
        </div>
        <Button variant='outline' size='sm' onClick={() => void load()} disabled={loading}>
          <RefreshCw className='size-4' />
          <span>{L('Refresh', 'تحديث')}</span>
        </Button>
      </div>

      {error && (
        <Alert variant='destructive' className='mb-4'>
          <AlertCircle className='size-4' />
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {loading ? (
        <p className='py-8 text-sm text-muted-foreground'>{t.loading}</p>
      ) : tickets.length === 0 ? (
        <Card>
          <CardContent className='py-12 text-center text-sm text-muted-foreground'>
            {L('No customer cases are currently assigned to you.', 'لا توجد حالات عملاء مخصصة لك حاليا.')}
          </CardContent>
        </Card>
      ) : (
        <div className='grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3'>
          {tickets.map((ticket) => (
            <TicketSquareCard
              key={ticket.id}
              ticket={ticket}
              locale={locale}
              role={user?.role ?? 'agent'}
            />
          ))}
        </div>
      )}
    </Main>
  )
}
