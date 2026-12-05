import { useState } from 'react'
import {
  Bell,
  BookOpen,
  Bot,
  CalendarClock,
  CheckCircle2,
  Database,
  Library,
  PanelLeftClose,
  Pin,
  Plus,
  Search,
  Sparkles,
  X,
} from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import type { Locale } from '@/lib/i18n'
import type { AgentChatSession, UserResponse } from '@/lib/types'
import type { AssistantView } from '@/routes/_authenticated/assistant'

interface AgentRailProps {
  locale: Locale
  user: UserResponse | null
  activeView: AssistantView
  onSelectView: (view: AssistantView) => void
  mainSession: AgentChatSession | null
  ticketSessions: AgentChatSession[]
  selectedSessionId: string | null
  onSelectSession: (sessionId: string) => void
  statusFilter: 'all' | 'active' | 'completed'
  onStatusFilterChange: (filter: 'all' | 'active' | 'completed') => void
  playbooksCount: number
  unreadAlertsCount: number
  sessionsLoading: boolean
  onCollapse: () => void
  onFocusComposer: () => void
}

export function AgentRail({
  locale,
  user,
  activeView,
  onSelectView,
  mainSession,
  ticketSessions,
  selectedSessionId,
  onSelectSession,
  statusFilter,
  onStatusFilterChange,
  playbooksCount,
  unreadAlertsCount,
  sessionsLoading,
  onCollapse,
  onFocusComposer,
}: AgentRailProps) {
  const L = (en: string, ar: string) => (locale === 'ar' ? ar : en)
  const [searchOpen, setSearchOpen] = useState(false)
  const [query, setQuery] = useState('')

  const filteredSessions = query.trim()
    ? ticketSessions.filter((s) =>
        s.title.toLowerCase().includes(query.trim().toLowerCase())
      )
    : ticketSessions

  const isAdmin = user?.role === 'admin'
  const isSupervisor = user?.role === 'supervisor'
  const isSpecialist = user?.role === 'agent'

  const userInitials = (user?.full_name || 'SV')
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() || '')
    .join('')

  const powerItems: Array<{
    id: AssistantView
    label: string
    icon: typeof CalendarClock
    badge?: number
  }> = [
    {
      id: 'routines',
      label: L('Alerts & Briefings', 'التنبيهات والملخصات'),
      icon: CalendarClock,
      badge: unreadAlertsCount > 0 ? unreadAlertsCount : undefined,
    },
    ...(!isAdmin
      ? [
          {
            id: 'skills' as AssistantView,
            label: L('Solution Guides', 'دليل الحلول'),
            icon: BookOpen,
            badge: playbooksCount > 0 ? playbooksCount : undefined,
          },
        ]
      : []),
  ]

  const spaceItems: Array<{
    id: AssistantView
    label: string
    icon: typeof Database
  }> = [
    ...(!isAdmin
      ? [
          {
            id: 'library' as AssistantView,
            label: L('Call Archive', 'أرشيف المكالمات'),
            icon: Library,
          },
          {
            id: 'memory' as AssistantView,
            label: L('Memory', 'الذاكرة المتعلمة'),
            icon: Database,
          },
        ]
      : [
          {
            id: 'tools' as AssistantView,
            label: L('Assistant Guide', 'دليل المساعد'),
            icon: Sparkles,
          },
        ]),
  ]

  const isMainSelected =
    activeView === 'chat' && Boolean(mainSession) && selectedSessionId === mainSession?.id

  return (
    <aside className='flex h-full w-[264px] shrink-0 flex-col border-e border-border bg-sidebar select-none'>
      {/* MuseWork-style Top Brand + Search + Collapse Header */}
      <div className='flex items-center justify-between gap-2 px-3 pt-3 pb-2.5'>
        <div className='flex min-w-0 items-center gap-2'>
          <span className='inline-flex size-7 shrink-0 items-center justify-center rounded-lg bg-[#01494F] text-[#01D6D0] shadow-xs'>
            <Bot className='size-4' />
          </span>
          <span className='truncate text-sm font-semibold tracking-tight text-foreground'>
            {L('SVR Copilot', 'مساعد SVR')}
          </span>
        </div>
        <div className='flex shrink-0 items-center gap-0.5'>
          {isSpecialist && (
            <Button
              type='button'
              variant='ghost'
              size='icon'
              className='size-7 text-muted-foreground hover:text-foreground'
              aria-label={L('Search side chats', 'بحث في المحادثات')}
              onClick={() => setSearchOpen((v) => !v)}
            >
              <Search className='size-3.5' />
            </Button>
          )}
          <Button
            type='button'
            variant='ghost'
            size='icon'
            className='size-7 text-muted-foreground hover:text-foreground'
            aria-label={L('Collapse navigation rail', 'إخفاء القائمة الجانبية')}
            onClick={onCollapse}
          >
            <PanelLeftClose className='size-3.5' />
          </Button>
        </div>
      </div>

      {/* Expandable Search Input for Specialist Side Chats */}
      {isSpecialist && searchOpen && (
        <div className='px-3 pb-2'>
          <div className='relative'>
            <Search className='pointer-events-none absolute start-2.5 top-2 size-3.5 text-muted-foreground' />
            <Input
              aria-label={L('Search side chats', 'بحث في المحادثات')}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={L('Search chats...', 'بحث في المحادثات...')}
              className='h-7 ps-8 pe-7 text-xs'
            />
            {query && (
              <button
                type='button'
                onClick={() => setQuery('')}
                aria-label={L('Clear search', 'مسح البحث')}
                className='absolute end-2 top-1.5 text-muted-foreground hover:text-foreground'
              >
                <X className='size-3.5' />
              </button>
            )}
          </div>
        </div>
      )}

      {/* Prominent Main Action Button matching MuseWork "+ New Task" */}
      <div className='px-3 pb-3'>
        <button
          type='button'
          onClick={() => {
            if (mainSession) {
              onSelectSession(mainSession.id)
            }
            onSelectView('chat')
            onFocusComposer()
          }}
          className={`flex w-full items-center justify-between gap-2 rounded-lg border px-3 py-2 text-start text-xs font-semibold shadow-xs transition-colors ${
            isMainSelected
              ? 'border-[#01D6D0]/50 bg-primary text-primary-foreground'
              : 'border-border bg-card text-foreground hover:bg-accent'
          }`}
        >
          <span className='flex items-center gap-2'>
            <Plus className='size-3.5' />
            <span>{L('Main', 'المحادثة الرئيسية')}</span>
          </span>
          <span className='size-2 shrink-0 rounded-full bg-[#00C853]' />
        </button>
      </div>

      {/* Grouped Sections + Boundary + Side Chats */}
      <div className='flex-1 space-y-4 overflow-y-auto px-2.5 pb-3'>
        {/* Powers Group */}
        <div className='space-y-0.5'>
          <div className='px-2 pb-1 text-[11px] font-medium text-muted-foreground'>
            {L('Powers', 'الأدوات الذكية')}
          </div>
          {powerItems.map((item) => {
            const Icon = item.icon
            const active = activeView === item.id
            return (
              <button
                key={item.id}
                type='button'
                onClick={() => onSelectView(item.id)}
                className={`flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-xs transition-colors ${
                  active
                    ? 'bg-accent font-medium text-foreground'
                    : 'text-foreground/80 hover:bg-accent/50 hover:text-foreground'
                }`}
              >
                <span className='flex min-w-0 items-center gap-2.5'>
                  <Icon className='size-3.5 shrink-0 text-muted-foreground' />
                  <span className='truncate'>{item.label}</span>
                </span>
                {typeof item.badge === 'number' && (
                  <span className='rounded-md bg-[#2979FF] px-1.5 py-0.5 text-[10px] font-semibold tabular-nums text-white'>
                    {item.badge}
                  </span>
                )}
              </button>
            )
          })}
        </div>

        {/* Space Group */}
        <div className='space-y-0.5'>
          <div className='px-2 pb-1 text-[11px] font-medium text-muted-foreground'>
            {L('Space', 'مساحة المعرفة')}
          </div>
          {spaceItems.map((item) => {
            const Icon = item.icon
            const active = activeView === item.id
            return (
              <button
                key={item.id}
                type='button'
                onClick={() => onSelectView(item.id)}
                className={`flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-xs transition-colors ${
                  active
                    ? 'bg-accent font-medium text-foreground'
                    : 'text-foreground/80 hover:bg-accent/50 hover:text-foreground'
                }`}
              >
                <span className='flex min-w-0 items-center gap-2.5'>
                  <Icon className='size-3.5 shrink-0 text-muted-foreground' />
                  <span className='truncate'>{item.label}</span>
                </span>
              </button>
            )
          })}
        </div>

        {/* Boundary between General Main/Workspace and Ticket Side Chats */}
        <div className='border-t border-border pt-3'>
          {isSpecialist ? (
            <div className='space-y-2'>
              <div className='flex items-center justify-between gap-1 px-2'>
                <span className='text-[11px] font-medium text-muted-foreground'>
                  {L('Side chats', 'المحادثات الجانبية')}
                </span>
                <div className='flex items-center gap-0.5 rounded-md bg-muted/60 p-0.5'>
                  {(['all', 'active', 'completed'] as const).map((f) => (
                    <button
                      key={f}
                      type='button'
                      onClick={() => onStatusFilterChange(f)}
                      className={`rounded px-1.5 py-0.5 text-[11px] font-medium transition-colors ${
                        statusFilter === f
                          ? 'bg-background text-foreground shadow-xs'
                          : 'text-muted-foreground hover:text-foreground'
                      }`}
                    >
                      {f === 'all'
                        ? L('All', 'الكل')
                        : f === 'active'
                          ? L('Live', 'نشطة')
                          : L('Done', 'منتهية')}
                    </button>
                  ))}
                </div>
              </div>

              {sessionsLoading && ticketSessions.length === 0 ? (
                <div className='px-2 py-2 text-xs text-muted-foreground'>
                  {L('Loading chats...', 'جاري التحميل...')}
                </div>
              ) : filteredSessions.length === 0 ? (
                <p className='px-2 py-1 text-xs leading-relaxed text-muted-foreground'>
                  {L(
                    'Open Copilot inside any assigned case to start its focused side chat.',
                    'افتح المساعد داخل أي حالة مخصصة لك لبدء محادثتها الجانبية هنا.'
                  )}
                </p>
              ) : (
                <div className='space-y-0.5'>
                  {filteredSessions.map((sess) => {
                    const active = activeView === 'chat' && selectedSessionId === sess.id
                    const completed = sess.status === 'completed'
                    return (
                      <button
                        key={sess.id}
                        type='button'
                        onClick={() => {
                          onSelectSession(sess.id)
                          onSelectView('chat')
                        }}
                        className={`flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-start text-xs transition-colors ${
                          active
                            ? 'bg-accent font-medium text-foreground'
                            : 'text-foreground/80 hover:bg-accent/50 hover:text-foreground'
                        }`}
                      >
                        <span className='flex min-w-0 items-center gap-2'>
                          <Pin className='size-3 shrink-0 text-muted-foreground' />
                          <span className='truncate' dir='auto'>
                            {sess.title}
                          </span>
                        </span>
                        <span className='flex shrink-0 items-center gap-1'>
                          {sess.unread_count > 0 && (
                            <Badge className='h-4 bg-[#2979FF] px-1.5 text-[10px] text-white tabular-nums'>
                              {sess.unread_count}
                            </Badge>
                          )}
                          {completed && <CheckCircle2 className='size-3.5 text-[#00C853]' />}
                        </span>
                      </button>
                    )
                  })}
                </div>
              )}
            </div>
          ) : (
            <p className='px-2 text-xs leading-relaxed text-muted-foreground'>
              {isAdmin
                ? L(
                    'Operations Assistant answers organization, supervisor, and pipeline questions in Main.',
                    'مساعد العمليات يجيب عن تقارير الأقسام والمشرفين وسير العمل في المحادثة الرئيسية.'
                  )
                : L(
                    'Supervisor Assistant tracks your 5 team specialists and response times in Main.',
                    'مساعد مشرف القسم يتابع أداء فريقك الخمسة ومواعيد الاستجابة في المحادثة الرئيسية.'
                  )}
            </p>
          )}
        </div>
      </div>

      {/* MuseWork-style Bottom Agent Card + Operator Profile Footer */}
      <div className='space-y-2.5 border-t border-border p-3'>
        <div className='rounded-xl border border-border bg-card p-2.5 shadow-xs'>
          <div className='flex items-center justify-between gap-2'>
            <div className='flex min-w-0 items-center gap-2'>
              <span className='inline-flex size-7 shrink-0 items-center justify-center rounded-lg bg-[#01494F] text-[#01D6D0]'>
                <Bot className='size-4' />
              </span>
              <div className='min-w-0'>
                <p className='truncate text-xs font-semibold text-foreground'>
                  {isAdmin
                    ? L('Exec Analyst', 'محلل العمليات')
                    : isSupervisor
                      ? L('Team Lead AI', 'مساعد المشرف')
                      : L('Care Colleague', 'مساعد الخدمة')}
                </p>
                <p className='truncate text-[11px] text-muted-foreground'>
                  Gemma 3 4B · Local
                </p>
              </div>
            </div>
          </div>
          <div className='mt-2.5 flex items-center justify-between border-t border-border/60 pt-2 text-[11px] text-muted-foreground tabular-nums'>
            <span className='inline-flex items-center gap-1' title={L('Alerts', 'التنبيهات')}>
              <Bell className='size-3' /> {unreadAlertsCount}
            </span>
            {isSpecialist && (
              <span className='inline-flex items-center gap-1' title={L('Side chats', 'المحادثات')}>
                <Pin className='size-3' /> {ticketSessions.length}
              </span>
            )}
            <span className='inline-flex items-center gap-1' title={L('Guides', 'الحلول')}>
              <BookOpen className='size-3' /> {playbooksCount}
            </span>
          </div>
        </div>

        <div className='flex items-center gap-2 px-0.5 text-xs'>
          <span className='inline-flex size-7 shrink-0 items-center justify-center rounded-full bg-[#01494F] font-semibold text-[#01D6D0]'>
            {userInitials}
          </span>
          <div className='min-w-0'>
            <p className='truncate font-medium text-foreground' dir='auto'>
              {user?.full_name || 'Operator'}
            </p>
            <p className='truncate text-[11px] text-muted-foreground'>
              {isAdmin
                ? L('Operations Admin', 'مدير العمليات')
                : isSupervisor
                  ? L('Department Supervisor', 'مشرف القسم')
                  : L('Care Specialist', 'موظف مختص')}
            </p>
          </div>
        </div>
      </div>
    </aside>
  )
}
