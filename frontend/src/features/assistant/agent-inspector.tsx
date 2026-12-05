import { Link } from '@tanstack/react-router'
import {
  Bell,
  Building2,
  CheckCheck,
  ExternalLink,
  GitBranch,
  LayoutDashboard,
  PhoneCall,
  Ticket as TicketIcon,
  User as UserIcon,
  X,
} from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { TicketStatusText } from '@/components/svr/status-badges'
import { AgentPersonaAvatar } from '@/components/svr/svr-avatars'
import { labelForCategory, labelForStatus, type Locale } from '@/lib/i18n'
import { formatUtcTimestamp } from '@/lib/taxonomy'
import type {
  AgentChatSession,
  AssistantNotificationItem,
  TicketE2ETrace,
} from '@/lib/types'

interface AgentInspectorProps {
  locale: Locale
  userRole?: string | null
  activeSession: AgentChatSession | null
  trace: TicketE2ETrace | null
  notifications: AssistantNotificationItem[]
  onClose: () => void
  onMarkRead: (notif: AssistantNotificationItem) => void
  onMarkAllRead: () => void
}

function getLocationInfo(n: AssistantNotificationItem, isAr: boolean): {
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
    return { Icon: PhoneCall, label: locLabel || (isAr ? 'التفاصيل' : 'Open'), href: locHref }
  }
  return { Icon: LayoutDashboard, label: isAr ? 'نظرة عامة' : 'Overview', href: '/overview' }
}

export function AgentInspector({
  locale,
  userRole,
  activeSession,
  trace,
  notifications,
  onClose,
  onMarkRead,
  onMarkAllRead,
}: AgentInspectorProps) {
  const isAr = locale === 'ar'
  const L = (en: string, ar: string) => (isAr ? ar : en)

  return (
    <aside className='absolute inset-y-0 end-0 z-20 flex h-full w-[300px] shrink-0 flex-col border-s border-border bg-sidebar shadow-xl 2xl:static 2xl:z-auto 2xl:shadow-none'>
      <div className='flex h-12 shrink-0 items-center justify-between gap-2 border-b border-border px-4'>
        <div className='flex items-center gap-2 text-xs font-medium'>
          {trace ? (
            <>
              <GitBranch className='size-4 text-muted-foreground' />
              <span>{L('Case Timeline', 'مسار الحالة')}</span>
            </>
          ) : (
            <>
              <Bell className='size-4 text-muted-foreground' />
              <span>{L('Recent Notifications', 'أحدث الإشعارات')}</span>
            </>
          )}
        </div>
        <Button
          type='button'
          variant='ghost'
          size='icon'
          className='size-7 text-muted-foreground'
          aria-label={L('Close details panel', 'إغلاق لوحة التفاصيل')}
          onClick={onClose}
        >
          <X className='size-4' />
        </Button>
      </div>

      <div className='flex-1 space-y-4 overflow-y-auto p-4 text-xs'>
        {trace ? (
          <>
            <div className='space-y-2 rounded-xl border border-border bg-card p-3'>
              <div className='flex flex-wrap items-center justify-between gap-1.5'>
                <span className='font-mono text-xs font-medium text-foreground'>
                  #{trace.ticket_id.slice(0, 4).toUpperCase()}
                </span>
                <TicketStatusText status={trace.status} locale={locale} />
              </div>
              <div className='flex flex-wrap gap-1.5 text-xs text-muted-foreground'>
                <span>{labelForCategory(trace.complaint_category, locale)}</span>
                <span>·</span>
                <span className='tabular-nums'>{trace.callback_attempts_count} {L('calls', 'مكالمات')}</span>
              </div>
              {trace.summary && (
                <p className='text-xs leading-relaxed text-foreground' dir='auto'>
                  {trace.summary}
                </p>
              )}
              <Link
                to='/tickets/$id'
                params={{ id: trace.ticket_id }}
                className='inline-flex items-center gap-1 pt-1 text-xs font-medium text-foreground hover:underline'
              >
                {L('Open case page', 'فتح صفحة الحالة')}
                <ExternalLink className='size-3.5 text-muted-foreground' />
              </Link>
            </div>

            <div className='space-y-2'>
              <div className='text-xs font-medium text-muted-foreground'>
                {L('Case Progress', 'خطوات المعالجة')}
              </div>
              <div className='space-y-3 border-s border-border ps-3'>
                {trace.timeline.map((step, i) => (
                  <div key={i} className='relative space-y-0.5'>
                    <span className='absolute -start-[17px] top-1 size-2 rounded-full bg-foreground/65' />
                    <div className='font-medium text-foreground'>{step.stage}</div>
                    <p className='text-xs leading-relaxed text-muted-foreground' dir='auto'>
                      {step.detail}
                    </p>
                    {step.timestamp && (
                      <div className='font-mono text-xs tabular-nums text-muted-foreground'>
                        {formatUtcTimestamp(step.timestamp, locale)}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>

            {trace.callback_calls.length > 0 && (
              <div className='space-y-2'>
                <div className='text-xs font-medium text-muted-foreground'>
                  {L('Recorded Calls', 'المكالمات المسجلة')}
                </div>
                {trace.callback_calls.map((c) => (
                  <div
                    key={c.call_id}
                    className='space-y-1 rounded-lg border border-border bg-card p-2.5'
                  >
                    <div className='flex items-center justify-between gap-2'>
                      <span className='flex items-center gap-1.5 font-medium'>
                        <PhoneCall className='size-3.5 text-muted-foreground' />
                        {L('Call', 'مكالمة')} #{c.attempt_number}
                      </span>
                      <Badge variant='secondary' className='text-xs'>
                        {labelForStatus(c.outcome, locale)}
                      </Badge>
                    </div>
                    <p className='text-xs text-muted-foreground' dir='auto'>
                      {c.report_summary || c.specialist_note || `${c.speaker_turns_count} ${L('turns', 'فقرات')}`}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </>
        ) : (
          <div className='space-y-3'>
            <div className='flex items-center justify-between gap-2'>
              <span className='text-xs font-medium text-muted-foreground'>
                {activeSession?.session_type === 'main'
                  ? L('Notifications & Briefings', 'التنبيهات والملخصات')
                  : L('Activity Alerts', 'تنبيهات العمل')}
              </span>
              {notifications.some((n) => !n.is_read) && (
                <Button
                  type='button'
                  variant='ghost'
                  size='sm'
                  className='h-7 px-2 text-xs'
                  onClick={onMarkAllRead}
                >
                  <CheckCheck className='size-3.5' />
                  {L('Mark read', 'تحديد كمقروء')}
                </Button>
              )}
            </div>

            {notifications.length === 0 ? (
              <div className='rounded-xl border border-dashed p-5 text-center text-xs text-muted-foreground'>
                {L('No notifications right now.', 'لا توجد إشعارات حاليا.')}
              </div>
            ) : (
              notifications.slice(0, 15).map((n) => {
                const isFromAgent =
                  String(n.payload?.source_type || 'agent') === 'agent'
                const loc = getLocationInfo(n, isAr)
                const LocIcon = loc.Icon

                return (
                  <div
                    key={n.id}
                    className={`space-y-1.5 rounded-xl border border-border p-3 transition-colors ${
                      n.is_read ? 'bg-card/50 opacity-80' : 'bg-surface-1'
                    }`}
                  >
                    <div className='flex items-start justify-between gap-2'>
                      <button
                        type='button'
                        onClick={() => onMarkRead(n)}
                        className='flex min-w-0 flex-1 items-start gap-2 text-start font-medium hover:underline'
                        dir='auto'
                      >
                        {isFromAgent ? (
                          <span className='mt-0.5 inline-flex shrink-0'>
                            <AgentPersonaAvatar role={userRole} size={18} animated={false} className='rounded-md' />
                          </span>
                        ) : (
                          <Bell className='mt-0.5 size-3.5 shrink-0 text-muted-foreground' />
                        )}
                        <span className='leading-snug'>{n.title}</span>
                      </button>
                      {!n.is_read && <span className='mt-1.5 size-2 shrink-0 rounded-full bg-[#2979FF]' />}
                    </div>
                    <p className='line-clamp-3 text-xs leading-relaxed text-muted-foreground whitespace-pre-wrap' dir='auto'>
                      {n.body}
                    </p>
                    <div className='flex items-center justify-between gap-2 pt-0.5 text-xs text-muted-foreground'>
                      <span className='tabular-nums'>{formatUtcTimestamp(n.created_at, locale)}</span>
                      <Link
                        to={loc.href as '/overview'}
                        className='inline-flex items-center gap-1 font-medium text-foreground hover:underline'
                      >
                        <LocIcon className='size-3.5 text-muted-foreground' />
                        <span>{loc.label}</span>
                      </Link>
                    </div>
                  </div>
                )
              })
            )}
          </div>
        )}
      </div>
    </aside>
  )
}
