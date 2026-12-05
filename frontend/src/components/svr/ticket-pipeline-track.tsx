import { AlertTriangle, CheckCircle2, Clock, Loader2, XCircle } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { SVR_TAG_BASE } from '@/components/svr/status-badges'
import type { Locale } from '@/lib/i18n'
import type { TicketPipelineStation } from '@/lib/types'

function formatStationDuration(st: TicketPipelineStation, locale: Locale): string {
  const isAr = locale === 'ar'
  if (st.duration_ms === null || st.duration_ms === undefined) {
    return isAr ? 'قيد الانتظار' : 'Pending'
  }
  const ms = st.duration_ms
  if (st.key === 'callback_wait' || st.key === 'resolution') {
    const sec = Math.max(0, Math.round(ms / 1000))
    if (sec < 60) return isAr ? `${sec} ث` : `${sec}s`
    const mins = Math.floor(sec / 60)
    const remS = sec % 60
    if (mins < 60) return isAr ? `${mins} د ${remS} ث` : `${mins}m ${remS}s`
    const hrs = Math.floor(mins / 60)
    const remM = mins % 60
    return isAr ? `${hrs} س ${remM} د` : `${hrs}h ${remM}m`
  }
  if (ms < 1000) return `${Math.round(ms)} ms`
  return `${(ms / 1000).toFixed(2)}s`
}

function stationBadgeColor(status: string): string {
  if (status === 'completed') return 'bg-[#00C853]'
  if (status === 'warning') return 'bg-[#EF6C00]'
  if (status === 'failed') return 'bg-[#FF1744]'
  if (status === 'active') return 'bg-[#0288D1]'
  return 'bg-[#616161]'
}

function stationLabel(status: string, locale: Locale): string {
  const L = (en: string, ar: string) => (locale === 'ar' ? ar : en)
  if (status === 'completed') return L('Done', 'مكتمل')
  if (status === 'warning') return L('Review', 'تنبيه')
  if (status === 'failed') return L('Error', 'خطأ')
  if (status === 'active') return L('Live', 'جاري')
  return L('Pending', 'انتظار')
}

function StationIcon({ status }: { status: string }) {
  if (status === 'completed') return <CheckCircle2 className='size-3.5 text-[#00C853]' />
  if (status === 'warning') return <AlertTriangle className='size-3.5 text-[#EF6C00]' />
  if (status === 'failed') return <XCircle className='size-3.5 text-[#FF1744]' />
  if (status === 'active') return <Loader2 className='size-3.5 animate-spin text-[#0288D1]' />
  return <Clock className='size-3.5 text-muted-foreground' />
}

export function TicketPipelineTrack({
  stations,
  locale,
}: {
  stations: TicketPipelineStation[]
  locale: Locale
}) {
  if (!stations || stations.length === 0) return null
  const isAr = locale === 'ar'
  const L = (en: string, ar: string) => (isAr ? ar : en)

  return (
    <Card className='mb-4'>
      <CardHeader className='pb-3'>
        <CardTitle className='text-sm font-semibold uppercase tracking-wide text-muted-foreground'>
          {L('Case Pipeline Journey & Time per Station', 'مسار التذكرة عبر المحطات وزمن كل مرحلة')}
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className='grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6'>
          {stations.map((st, idx) => (
            <div
              key={st.key}
              className='relative flex flex-col justify-between gap-2 rounded-lg border border-border bg-card p-3'
            >
              <div className='flex items-center justify-between gap-1.5'>
                <span className='inline-flex items-center gap-1.5 text-xs font-semibold text-foreground'>
                  <StationIcon status={st.status} />
                  <span>
                    {idx + 1}. {isAr ? st.label_ar : st.label_en}
                  </span>
                </span>
              </div>

              <div className='flex items-center justify-between gap-2'>
                <span className={`${SVR_TAG_BASE} ${stationBadgeColor(st.status)}`}>
                  {stationLabel(st.status, locale)}
                </span>
                <span className='font-mono text-xs font-bold tabular-nums text-foreground' dir='ltr'>
                  {formatStationDuration(st, locale)}
                </span>
              </div>

              <p className='line-clamp-2 text-xs leading-snug text-muted-foreground' dir='auto'>
                {isAr ? st.detail_ar : st.detail_en}
              </p>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  )
}
