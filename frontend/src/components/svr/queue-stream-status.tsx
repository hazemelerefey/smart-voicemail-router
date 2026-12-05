import { Link } from '@tanstack/react-router'
import { ArrowUpRight, RefreshCw, Trash2 } from 'lucide-react'
import { useSvr, type WsFeedItem, type WsStatus } from '@/context/svr-provider'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { cn } from '@/lib/utils'

function formatClock(iso: string | null, locale: 'en' | 'ar'): string {
  if (!iso) return '-'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '-'
  return d.toLocaleTimeString(locale === 'ar' ? 'ar-EG' : 'en-US', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
}

function SignalBars({ status }: { status: WsStatus }) {
  const activeCount = status === 'connected' ? 3 : status === 'connecting' || status === 'reconnecting' ? 2 : 1
  const activeColor =
    status === 'connected'
      ? 'fill-[#2979FF]'
      : status === 'connecting' || status === 'reconnecting'
        ? 'fill-status-warning'
        : 'fill-muted-foreground'

  return (
    <svg viewBox='0 0 14 12' className='size-3.5 shrink-0' aria-hidden='true'>
      <rect x='1' y='7' width='2.5' height='4' rx='0.5' className={activeCount >= 1 ? activeColor : 'fill-foreground/15'} />
      <rect x='5.5' y='4' width='2.5' height='7' rx='0.5' className={activeCount >= 2 ? activeColor : 'fill-foreground/15'} />
      <rect x='10' y='1' width='2.5' height='10' rx='0.5' className={activeCount >= 3 ? activeColor : 'fill-foreground/15'} />
    </svg>
  )
}

function describeFeedItem(item: WsFeedItem, isAr: boolean): {
  title: string
  subtitle: string
  to: '/tickets/$id' | '/admin/settings' | '/departments'
  ticketId?: string
} {
  const ev = item.event
  if (ev.type === 'settings_updated' || ev.type === 'settings.updated') {
    return {
      title: isAr ? 'تم تحديث إعدادات التشغيل' : 'Settings updated',
      subtitle: isAr ? 'الإعدادات الجديدة مفعلة الآن' : 'Updated preferences active',
      to: '/admin/settings',
    }
  }
  const shortId = ev.ticket_id ? `#${ev.ticket_id.slice(0, 4).toUpperCase()}` : ''
  const title = isAr ? `تحديث الحالة ${shortId}` : `Case update ${shortId}`
  const parts: string[] = []
  if (typeof ev.status === 'string' && ev.status) parts.push(ev.status.replace(/_/g, ' '))
  if (typeof ev.queue_priority === 'string' && ev.queue_priority) parts.push(ev.queue_priority)
  const subtitle = parts.length > 0 ? parts.join(' · ') : (isAr ? 'تحديث مباشر' : 'Live update')

  if (ev.ticket_id) {
    return { title, subtitle, to: '/tickets/$id', ticketId: ev.ticket_id }
  }
  return { title, subtitle, to: '/departments' }
}

export function QueueStreamStatus() {
  const {
    locale,
    wsStatus,
    wsConnectedAt,
    wsFeed,
    wsUnreadCount,
    markWsFeedRead,
    clearWsFeed,
    reconnectWs,
  } = useSvr()
  const isAr = locale === 'ar'

  const statusText =
    wsStatus === 'connected'
      ? isAr
        ? 'متصل'
        : 'Connected'
      : wsStatus === 'reconnecting' || wsStatus === 'connecting'
        ? isAr
          ? 'جاري الاتصال'
          : 'Connecting'
        : isAr
          ? 'غير متصل'
          : 'Offline'

  return (
    <Popover
      onOpenChange={(open) => {
        if (open) markWsFeedRead()
      }}
    >
      <PopoverTrigger asChild>
        <Button
          variant='outline'
          size='sm'
          className='hidden h-8 gap-2 px-2.5 text-xs font-medium md:inline-flex'
          aria-label={isAr ? `حالة الاتصال: ${statusText}` : `Connection status: ${statusText}`}
        >
          <SignalBars status={wsStatus} />
          <span
            className={cn(
              'font-medium',
              wsStatus === 'connected' && 'text-[#2979FF]',
              (wsStatus === 'reconnecting' || wsStatus === 'connecting') && 'text-status-warning-fg',
              wsStatus === 'offline' && 'text-muted-foreground'
            )}
          >
            {statusText}
          </span>
          {wsUnreadCount > 0 && (
            <Badge
              variant='secondary'
              className='h-4 min-w-4 justify-center px-1 font-mono text-xs font-medium tabular-nums text-foreground'
            >
              {wsUnreadCount}
            </Badge>
          )}
        </Button>
      </PopoverTrigger>

      <PopoverContent
        align='end'
        className='w-80 max-w-[calc(100vw-2rem)] p-0 sm:w-96 dark:border-white/15 dark:bg-[#000000]'
      >
        <div className='flex items-center justify-between border-b px-4 py-3 dark:border-white/10 dark:bg-[#000000]'>
          <div className='flex items-center gap-2'>
            <SignalBars status={wsStatus} />
            <span className='text-xs font-medium'>
              {isAr ? 'التحديثات المباشرة' : 'Recent Updates'}
            </span>
          </div>
          <div className='flex items-center gap-2'>
            {wsConnectedAt && (
              <span className='font-mono text-xs tabular-nums text-muted-foreground'>
                {formatClock(wsConnectedAt, locale)}
              </span>
            )}
            <Badge
              variant={wsStatus === 'connected' ? 'secondary' : 'outline'}
              className={cn(
                'px-2 py-0.5 text-xs font-medium',
                wsStatus === 'connected' && 'text-[#2979FF]',
                (wsStatus === 'reconnecting' || wsStatus === 'connecting') && 'text-status-warning-fg',
                wsStatus === 'offline' && 'text-muted-foreground'
              )}
            >
              {statusText}
            </Badge>
          </div>
        </div>

        <div className='max-h-72 overflow-y-auto'>
          {wsFeed.length === 0 ? (
            <div className='px-4 py-6 text-center'>
              <p className='text-xs font-medium text-foreground'>
                {isAr ? 'متصل بالتحديثات الفورية' : 'Listening for updates'}
              </p>
              <p className='mt-1 text-xs text-muted-foreground'>
                {isAr
                  ? 'تظهر هنا التغييرات الجديدة فور وصولها.'
                  : 'New customer cases and updates appear here automatically.'}
              </p>
            </div>
          ) : (
            <div className='divide-y'>
              {wsFeed.map((item) => {
                const info = describeFeedItem(item, isAr)
                const content = (
                  <div className='flex items-start justify-between gap-3 px-4 py-2.5 transition-colors motion-reduce:transition-none hover:bg-muted/50'>
                    <div className='min-w-0 flex-1'>
                      <p className='truncate text-xs font-medium text-foreground'>{info.title}</p>
                      <p className='mt-0.5 truncate text-xs text-muted-foreground'>
                        {info.subtitle}
                      </p>
                    </div>
                    <div className='flex shrink-0 items-center gap-1.5'>
                      <span className='font-mono text-xs tabular-nums text-muted-foreground'>
                        {formatClock(item.receivedAt, locale)}
                      </span>
                      <ArrowUpRight className='size-3.5 text-muted-foreground' />
                    </div>
                  </div>
                )
                return info.to === '/tickets/$id' && info.ticketId ? (
                  <Link key={item.id} to='/tickets/$id' params={{ id: info.ticketId }} className='block'>
                    {content}
                  </Link>
                ) : (
                  <Link key={item.id} to={info.to === '/tickets/$id' ? '/departments' : info.to} className='block'>
                    {content}
                  </Link>
                )
              })}
            </div>
          )}
        </div>

        <div className='flex items-center justify-end gap-1.5 border-t px-4 py-2.5 dark:border-white/10 dark:bg-[#000000]'>
          {wsFeed.length > 0 && (
            <Button
              type='button'
              variant='ghost'
              size='sm'
              className='h-7 gap-1 px-2 text-xs text-muted-foreground'
              onClick={clearWsFeed}
            >
              <Trash2 className='size-3.5' />
              <span>{isAr ? 'مسح' : 'Clear'}</span>
            </Button>
          )}
          <Button
            type='button'
            variant='outline'
            size='sm'
            className='h-7 gap-1.5 px-2.5 text-xs'
            onClick={reconnectWs}
          >
            <RefreshCw className='size-3.5' />
            <span>{isAr ? 'إعادة اتصال' : 'Reconnect'}</span>
          </Button>
        </div>
      </PopoverContent>
    </Popover>
  )
}
