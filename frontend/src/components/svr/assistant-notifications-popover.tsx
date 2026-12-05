import { useCallback, useEffect, useState } from 'react'
import { Link } from '@tanstack/react-router'
import {
  Bell,
  Building2,
  CalendarClock,
  CheckCheck,
  LayoutDashboard,
  Loader2,
  PhoneCall,
  Ticket as TicketIcon,
  User as UserIcon,
} from 'lucide-react'
import { toast } from 'sonner'
import { useSvr } from '@/context/svr-provider'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { AgentPersonaAvatar } from '@/components/svr/svr-avatars'
import { api } from '@/lib/api'
import { formatUtcTimestamp } from '@/lib/taxonomy'
import type { AssistantNotificationItem } from '@/lib/types'

function resolveLocation(n: AssistantNotificationItem, isAr: boolean): {
  Icon: typeof TicketIcon
  label: string
  href: string
} {
  const payload = n.payload || {}
  const locType = String(payload.location_type || '')
  const locLabel = String(payload.location_label || '')
  const locHref = String(payload.location_href || '')

  if (locType === 'employee' && locHref) {
    return { Icon: UserIcon, label: locLabel || (isAr ? 'ملف الموظف' : 'Specialist'), href: locHref }
  }
  if (locType === 'department' && locHref) {
    return { Icon: Building2, label: locLabel || (isAr ? 'القسم' : 'Department'), href: locHref }
  }
  if (n.ticket_id) {
    return {
      Icon: TicketIcon,
      label: locLabel || (isAr ? `الحالة #${n.ticket_id.slice(0, 4).toUpperCase()}` : `Case #${n.ticket_id.slice(0, 4).toUpperCase()}`),
      href: `/tickets/${n.ticket_id}`,
    }
  }
  if (locHref && locHref !== '/overview') {
    return { Icon: PhoneCall, label: locLabel || (isAr ? 'عرض' : 'Open'), href: locHref }
  }
  return { Icon: LayoutDashboard, label: isAr ? 'نظرة عامة' : 'Overview', href: '/overview' }
}

export function AssistantNotificationsPopover() {
  const { user, locale, wsVersion } = useSvr()
  const isAr = locale === 'ar'
  const L = (en: string, ar: string) => (isAr ? ar : en)

  const [open, setOpen] = useState(false)
  const [items, setItems] = useState<AssistantNotificationItem[]>([])
  const [unreadCount, setUnreadCount] = useState(0)
  const [loading, setLoading] = useState(false)
  const [busyAction, setBusyAction] = useState(false)

  const loadNotifications = useCallback(async () => {
    if (!user) return
    setLoading(true)
    try {
      const res = await api.listAssistantNotifications({ limit: 25 })
      setItems(res.items)
      setUnreadCount(res.unread_count)
    } catch {
      // Keep quiet on background poll error
    } finally {
      setLoading(false)
    }
  }, [user])

  useEffect(() => {
    void loadNotifications()
  }, [loadNotifications, wsVersion])

  const handleMarkRead = async (notif: AssistantNotificationItem) => {
    if (notif.is_read) return
    try {
      const updated = await api.markNotificationRead(notif.id)
      setItems((prev) => prev.map((it) => (it.id === notif.id ? updated : it)))
      setUnreadCount((n) => Math.max(0, n - 1))
    } catch {
      // Ignore single mark error
    }
  }

  const handleMarkAllRead = async () => {
    setBusyAction(true)
    try {
      await api.markAllNotificationsRead()
      setItems((prev) => prev.map((it) => ({ ...it, is_read: true })))
      setUnreadCount(0)
    } catch (err) {
      toast.error(err instanceof Error ? err.message : L('Failed to mark read', 'فشل التحديث'))
    } finally {
      setBusyAction(false)
    }
  }

  const handleGenerateBriefing = async () => {
    setBusyAction(true)
    try {
      const created = await api.generateDailyBriefing()
      setItems((prev) => [created, ...prev])
      setUnreadCount((n) => n + 1)
      toast.success(L('Daily briefing added', 'تمت إضافة الملخص اليومي'))
    } catch (err) {
      toast.error(err instanceof Error ? err.message : L('Failed to create briefing', 'تعذر إنشاء الملخص'))
    } finally {
      setBusyAction(false)
    }
  }

  if (!user) return null

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button
          type='button'
          variant='ghost'
          size='sm'
          className='relative h-8 w-8 p-0'
          aria-label={L('Notifications', 'الإشعارات')}
        >
          <Bell className='size-4' />
          {unreadCount > 0 && (
            <span className='absolute -end-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-destructive px-1 font-mono text-xs font-medium tabular-nums text-white'>
              {unreadCount > 99 ? '99+' : unreadCount}
            </span>
          )}
        </Button>
      </PopoverTrigger>
      <PopoverContent align='end' className='w-[360px] p-0 sm:w-[400px] dark:border-white/15 dark:bg-[#000000]'>
        <div className='flex items-center justify-between border-b px-3.5 py-2.5 dark:border-white/10 dark:bg-[#000000]'>
          <div className='flex items-center gap-2 text-xs font-medium'>
            <Bell className='size-4 text-muted-foreground' />
            <span>{L('Notifications', 'الإشعارات')}</span>
            {unreadCount > 0 && (
              <Badge variant='secondary' className='h-5 px-1.5 text-xs tabular-nums'>
                {unreadCount}
              </Badge>
            )}
          </div>
          <div className='flex items-center gap-1'>
            <Button
              type='button'
              variant='ghost'
              size='sm'
              disabled={busyAction}
              className='h-7 px-2 text-xs'
              onClick={() => void handleGenerateBriefing()}
              title={L('Generate Daily Summary', 'إنشاء ملخص اليوم')}
            >
              <CalendarClock className='size-3.5' />
              {L('Summary', 'ملخص')}
            </Button>
            {unreadCount > 0 && (
              <Button
                type='button'
                variant='ghost'
                size='sm'
                disabled={busyAction}
                className='h-7 px-2 text-xs'
                onClick={() => void handleMarkAllRead()}
                title={L('Mark all read', 'تحديد الكل كمقروء')}
              >
                <CheckCheck className='size-3.5' />
              </Button>
            )}
          </div>
        </div>

        <div className='max-h-[380px] divide-y overflow-y-auto'>
          {loading && items.length === 0 ? (
            <div className='flex items-center justify-center gap-2 py-8 text-xs text-muted-foreground'>
              <Loader2 className='size-4 animate-spin' />
              {L('Loading notifications...', 'جاري التحميل...')}
            </div>
          ) : items.length === 0 ? (
            <div className='p-6 text-center text-xs text-muted-foreground'>
              {L(
                'No notifications right now. AI assistant alerts and daily summaries appear here.',
                'لا توجد إشعارات حاليا. تظهر هنا تنبيهات المساعد الذكي والملخصات اليومية.'
              )}
            </div>
          ) : (
            items.map((n) => {
              const isFromAgent = String(n.payload?.source_type || 'agent') === 'agent'
              const loc = resolveLocation(n, isAr)
              const LocIcon = loc.Icon

              return (
                <div
                  key={n.id}
                  className={`space-y-1.5 p-3 text-xs transition-colors hover:bg-muted/40 dark:hover:bg-[#111111] ${
                    n.is_read ? 'opacity-75 dark:bg-[#000000]' : 'bg-surface-1 dark:bg-[#0a0a0a]'
                  }`}
                >
                  <div className='flex items-start justify-between gap-2'>
                    <button
                      type='button'
                      onClick={() => void handleMarkRead(n)}
                      className='flex min-w-0 flex-1 items-start gap-2 text-start font-medium hover:underline'
                      dir='auto'
                    >
                      {isFromAgent ? (
                        <span
                          className='mt-0.5 inline-flex shrink-0 items-center'
                          title={L('Notification from AI Agent', 'إشعار من المساعد الذكي')}
                        >
                          <AgentPersonaAvatar role={user?.role} size={18} animated={false} className='rounded-md' />
                        </span>
                      ) : (
                        <Bell className='mt-0.5 size-3.5 shrink-0 text-muted-foreground' />
                      )}
                      <span className='leading-snug'>{n.title}</span>
                    </button>
                    {!n.is_read && <span className='mt-1.5 size-2 shrink-0 rounded-full bg-[#2979FF]' />}
                  </div>

                  <p className='line-clamp-2 text-xs leading-relaxed text-muted-foreground whitespace-pre-wrap' dir='auto'>
                    {n.body}
                  </p>

                  <div className='flex items-center justify-between gap-2 pt-0.5 text-xs text-muted-foreground'>
                    <span className='tabular-nums'>{formatUtcTimestamp(n.created_at, locale)}</span>
                    <div className='flex items-center gap-3'>
                      <Link
                        to={loc.href as '/overview'}
                        onClick={() => setOpen(false)}
                        className='inline-flex items-center gap-1 font-medium text-foreground hover:underline'
                      >
                        <LocIcon className='size-3.5 text-muted-foreground' />
                        <span>{loc.label}</span>
                      </Link>
                    </div>
                  </div>
                </div>
              )
            })
          )}
        </div>

        <div className='border-t bg-surface-1 px-3 py-2 text-center dark:border-white/10 dark:bg-[#000000]'>
          <Link
            to='/assistant'
            search={{ view: 'routines' }}
            onClick={() => setOpen(false)}
            className='text-xs font-medium text-foreground hover:underline'
          >
            {L('View All Alerts & Briefings', 'عرض كل التنبيهات والملخصات')}
          </Link>
        </div>
      </PopoverContent>
    </Popover>
  )
}
