import { useState } from 'react'
import { Link } from '@tanstack/react-router'
import {
  Activity,
  ArrowLeftRight,
  Blocks,
  CalendarClock,
  CheckCircle2,
  LayoutGrid,
  Library,
  Lightbulb,
  MessageSquare,
  PanelLeftClose,
  Pin,
  Plus,
  Puzzle,
  Search,
  UserCog,
  X,
} from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { SVR_TAG_BASE } from '@/components/svr/status-badges'
import { AgentPersonaAvatar, OperatorProfileAvatar } from '@/components/svr/svr-avatars'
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
  antipatternsCount: number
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
  antipatternsCount,
  unreadAlertsCount,
  sessionsLoading,
  onCollapse,
  onFocusComposer,
}: AgentRailProps) {
  const L = (en: string, ar: string) => (locale === 'ar' ? ar : en)
  const [searchOpen, setSearchOpen] = useState(false)
  const [query, setQuery] = useState('')

  const trimmedQuery = query.trim().toLowerCase()
  const filteredSessions = trimmedQuery
    ? ticketSessions.filter((s) => s.title.toLowerCase().includes(trimmedQuery))
    : ticketSessions

  const isAdmin = user?.role === 'admin'
  const isSupervisor = user?.role === 'supervisor'
  const isSpecialist = user?.role === 'agent'

  const personaName = isAdmin
    ? L('Sada · Exec Analyst', 'صدى · محلل العمليات')
    : isSupervisor
      ? L('Sada · Team Lead AI', 'صدى · مساعد المشرف')
      : L('Sada · Care Colleague', 'صدى · مساعد الخدمة')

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
    {
      id: 'skills',
      label: L('Solution Guides', 'دليل الحلول'),
      icon: Puzzle,
      badge: playbooksCount > 0 ? playbooksCount : undefined,
    },
    {
      id: 'tools',
      label: L('Capabilities', 'الأدوات والصلاحيات'),
      icon: Blocks,
    },
  ]

  const spaceItems: Array<{
    id: AssistantView
    label: string
    icon: typeof Lightbulb
  }> = [
    {
      id: 'memory',
      label: L('Memory', 'الذاكرة المتعلمة'),
      icon: Lightbulb,
    },
    {
      id: 'library',
      label: L('Call Archive', 'أرشيف المكالمات'),
      icon: Library,
    },
  ]

  const filteredPowers = trimmedQuery
    ? powerItems.filter((item) => item.label.toLowerCase().includes(trimmedQuery))
    : powerItems
  const filteredSpaces = trimmedQuery
    ? spaceItems.filter((item) => item.label.toLowerCase().includes(trimmedQuery))
    : spaceItems

  const isMainSelected =
    activeView === 'chat' && Boolean(mainSession) && selectedSessionId === mainSession?.id

  const activeThreadsCount = 1 + (isSpecialist ? ticketSessions.length : 0)
  const totalMemoryCount = playbooksCount + antipatternsCount
  const roleDashboardRoute = isAdmin
    ? '/system-performance'
    : isSupervisor
      ? '/overview'
      : '/tickets'
  const roleDashboardLabel = isAdmin
    ? L('Open System Performance', 'فتح أداء النظام')
    : isSupervisor
      ? L('Open Team Overview', 'فتح لوحة القسم')
      : L('Open My Cases', 'فتح حالاتي')

  return (
    <aside className='flex h-full w-[264px] shrink-0 flex-col border-e border-border bg-sidebar select-none'>
      {/* Top Brand + Search + Collapse */}
      <div className='flex items-center justify-between gap-2 px-3 pt-3 pb-2.5'>
        <div className='flex min-w-0 items-center gap-2'>
          <AgentPersonaAvatar role={user?.role} size={26} animated={false} className='rounded-lg' />
          <span className='truncate text-sm font-semibold tracking-tight text-foreground'>
            {L('Sada', 'صدى')}
          </span>
        </div>
        <div className='flex shrink-0 items-center gap-0.5'>
          <Button
            type='button'
            variant='ghost'
            size='icon'
            className='size-7 text-muted-foreground hover:text-foreground'
            aria-label={L('Search workspace and chats', 'بحث في المحادثات والأدوات')}
            title={L('Search workspace and chats', 'بحث في المحادثات والأدوات')}
            onClick={() => setSearchOpen((v) => !v)}
          >
            <Search className='size-3.5' />
          </Button>
          <Button
            type='button'
            variant='ghost'
            size='icon'
            className='size-7 text-muted-foreground hover:text-foreground'
            aria-label={L('Collapse navigation rail', 'إخفاء القائمة الجانبية')}
            title={L('Collapse navigation rail', 'إخفاء القائمة الجانبية')}
            onClick={onCollapse}
          >
            <PanelLeftClose className='size-3.5' />
          </Button>
        </div>
      </div>

      {/* Expandable Search Input */}
      {searchOpen && (
        <div className='px-3 pb-2'>
          <div className='relative'>
            <Search className='pointer-events-none absolute start-2.5 top-2 size-3.5 text-muted-foreground' />
            <Input
              aria-label={L('Search workspace and chats', 'بحث في المحادثات والأدوات')}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={
                isSpecialist
                  ? L('Filter chats or tools...', 'تصفية المحادثات أو الأدوات...')
                  : L('Filter tools & views...', 'تصفية الأدوات...')
              }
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

      {/* Primary Action Button matching reference "[+] Main" */}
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
          className={`flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-start text-xs font-medium transition-colors ${
            isMainSelected
              ? 'bg-accent text-foreground'
              : 'text-foreground/90 hover:bg-accent/60'
          }`}
        >
          <span className='inline-flex size-4 shrink-0 items-center justify-center rounded border border-border bg-card text-foreground'>
            <Plus className='size-3' />
          </span>
          <span className='flex-1 truncate'>{L('Main', 'المحادثة الرئيسية')}</span>
        </button>
      </div>

      {/* Grouped Sections + Boundary + Side Chats */}
      <div className='flex-1 space-y-4 overflow-y-auto px-2.5 pb-3'>
        {/* Powers Group */}
        <div className='space-y-0.5'>
          <div className='px-2 pb-1 text-[11px] font-medium text-muted-foreground'>
            {L('Powers', 'الأدوات الذكية')}
          </div>
          {filteredPowers.map((item) => {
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
                  <span className={`${SVR_TAG_BASE} bg-[#2979FF] px-1.5 py-0 text-[10px] tabular-nums`}>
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
          {filteredSpaces.map((item) => {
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

        {/* Clear Boundary Between General Workspace and Ticket Side Chats */}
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
                          {completed && <CheckCircle2 className='size-3.5 text-muted-foreground' />}
                        </span>
                      </button>
                    )
                  })}
                </div>
              )}
            </div>
          ) : (
            <div className='space-y-1.5'>
              <div className='px-2 text-[11px] font-medium text-muted-foreground'>
                {L('Main Workspace', 'المساحة الرئيسية')}
              </div>
              {mainSession && (
                <button
                  type='button'
                  onClick={() => {
                    onSelectSession(mainSession.id)
                    onSelectView('chat')
                  }}
                  className={`flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-start text-xs transition-colors ${
                    isMainSelected
                      ? 'bg-accent font-medium text-foreground'
                      : 'text-foreground/80 hover:bg-accent/50 hover:text-foreground'
                  }`}
                >
                  <span className='truncate'>{L('Main', 'المحادثة الرئيسية')}</span>
                  <span className='size-1.5 shrink-0 rounded-full bg-foreground/60' />
                </button>
              )}
              <p className='px-2 pt-1 text-[11px] leading-relaxed text-muted-foreground'>
                {isAdmin
                  ? L(
                      'Scoped for department, supervisor, and pipeline oversight.',
                      'مخصص لمتابعة أداء الأقسام والمشرفين وكفاءة مسار التذاكر.'
                    )
                  : L(
                      'Scoped for your 5 department specialists and team SLA targets.',
                      'مخصص لمتابعة فريقك ومعدلات الاستجابة داخل قسمك.'
                    )}
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Reference Bottom Agent Persona Card + Working Operator Profile Bar */}
      <div className='space-y-2.5 border-t border-border p-3'>
        <div className='rounded-xl border border-border bg-card/80 p-3 shadow-xs'>
          <div className='flex items-center justify-between gap-2'>
            <div className='flex min-w-0 items-center gap-2.5'>
              <AgentPersonaAvatar role={user?.role} size={36} animated />
              <div className='min-w-0'>
                <div className='flex items-center gap-1.5'>
                  <p className='truncate text-xs font-semibold text-foreground'>
                    {personaName}
                  </p>
                  <button
                    type='button'
                    onClick={() => onSelectView('tools')}
                    title={L('View persona capabilities and tools', 'عرض صلاحيات وأدوات المساعد')}
                    aria-label={L('View persona capabilities and tools', 'عرض صلاحيات وأدوات المساعد')}
                    className='inline-flex size-5 items-center justify-center rounded text-muted-foreground transition-colors hover:bg-accent hover:text-foreground'
                  >
                    <ArrowLeftRight className='size-3' />
                  </button>
                </div>
                <p className='truncate text-[11px] text-muted-foreground'>
                  {L('Gemma 3 4B · On-Prem', 'Gemma 3 4B · محلي')}
                </p>
              </div>
            </div>
          </div>

          <div className='mt-3 flex items-center justify-between border-t border-border/60 pt-2.5 text-[11px] text-muted-foreground tabular-nums'>
            <button
              type='button'
              onClick={() => {
                if (mainSession) onSelectSession(mainSession.id)
                onSelectView('chat')
              }}
              title={L('Active conversations', 'المحادثات النشطة')}
              aria-label={L('Active conversations', 'المحادثات النشطة')}
              className='inline-flex items-center gap-1 rounded px-1 py-0.5 transition-colors hover:bg-accent hover:text-foreground'
            >
              <MessageSquare className='size-3.5' />
              <span>{activeThreadsCount}</span>
            </button>
            <button
              type='button'
              onClick={() => onSelectView('skills')}
              title={L('Solution guides', 'دليل الحلول')}
              aria-label={L('Solution guides', 'دليل الحلول')}
              className='inline-flex items-center gap-1 rounded px-1 py-0.5 transition-colors hover:bg-accent hover:text-foreground'
            >
              <LayoutGrid className='size-3.5' />
              <span>{playbooksCount}</span>
            </button>
            <button
              type='button'
              onClick={() => onSelectView('routines')}
              title={L('Unread alerts', 'التنبيهات غير المقروءة')}
              aria-label={L('Unread alerts', 'التنبيهات غير المقروءة')}
              className='inline-flex items-center gap-1 rounded px-1 py-0.5 transition-colors hover:bg-accent hover:text-foreground'
            >
              <CalendarClock className='size-3.5' />
              <span>{unreadAlertsCount}</span>
            </button>
            <button
              type='button'
              onClick={() => onSelectView('memory')}
              title={L('Learned memory lessons', 'الدروس المتعلمة')}
              aria-label={L('Learned memory lessons', 'الدروس المتعلمة')}
              className='inline-flex items-center gap-1 rounded px-1 py-0.5 transition-colors hover:bg-accent hover:text-foreground'
            >
              <Lightbulb className='size-3.5' />
              <span>{totalMemoryCount}</span>
            </button>
          </div>
        </div>

        {/* Bottom Operator Profile Strip */}
        <div className='flex items-center justify-between gap-2 px-0.5 text-xs'>
          <Link
            to='/account'
            className='flex min-w-0 flex-1 items-center gap-2 rounded-lg py-0.5 transition-colors hover:opacity-90'
          >
            <OperatorProfileAvatar
              name={user?.full_name || 'Operator'}
              role={user?.role}
              size={28}
              rounded='full'
            />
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
          </Link>

          <div className='flex shrink-0 items-center gap-1.5'>
            <Link
              to='/account'
              title={L('Account & Profile', 'الحساب والملف الشخصي')}
              aria-label={L('Account & Profile', 'الحساب والملف الشخصي')}
              className='inline-flex size-7 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-accent hover:text-foreground'
            >
              <UserCog className='size-3.5' />
            </Link>
            <Link
              to={roleDashboardRoute as '/overview'}
              title={roleDashboardLabel}
              aria-label={roleDashboardLabel}
              className='inline-flex items-center gap-1 rounded-md border border-border bg-card px-2 py-1 text-[11px] font-medium text-foreground tabular-nums transition-colors hover:bg-accent'
            >
              <Activity className='size-3 text-muted-foreground' />
              <span>{totalMemoryCount + unreadAlertsCount}</span>
            </Link>
          </div>
        </div>
      </div>
    </aside>
  )
}
