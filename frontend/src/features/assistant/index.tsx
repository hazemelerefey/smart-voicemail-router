import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useSearch } from '@tanstack/react-router'
import {
  ArrowUp,
  Bell,
  Bot,
  CalendarClock,
  Check,
  CheckCircle2,
  Clock,
  Copy,
  FileText,
  GitBranch,
  ImagePlus,
  Loader2,
  MoreHorizontal,
  PanelLeftOpen,
  PanelRight,
  Plus,
  RefreshCw,
  Sparkles,
  X,
} from 'lucide-react'
import { toast } from 'sonner'
import { useSvr } from '@/context/svr-provider'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { ChatMarkdown } from '@/components/svr/chat-markdown'
import { CopilotBriefCard } from '@/components/svr/copilot-brief-card'
import { api } from '@/lib/api'
import { formatUtcTimestamp } from '@/lib/taxonomy'
import type {
  AgentChatMessage,
  AgentChatSession,
  AssistantNotificationItem,
  CopilotBrief,
  TicketE2ETrace,
} from '@/lib/types'
import type { AssistantView } from '@/routes/_authenticated/assistant'
import { AgentInspector } from './agent-inspector'
import { AgentRail } from './agent-rail'
import {
  LibraryView,
  MemoryView,
  RoutinesView,
  SkillsView,
  ToolsView,
} from './agent-views'

export function AssistantWorkspacePage() {
  const { user, locale, wsVersion } = useSvr()
  const search = useSearch({ from: '/_authenticated/assistant' })
  const L = (en: string, ar: string) => (locale === 'ar' ? ar : en)
  const isSupervisor = user?.role === 'supervisor' || user?.role === 'admin'
  const isAdmin = user?.role === 'admin'

  const [railCollapsed, setRailCollapsed] = useState(false)
  const [inspectorOpen, setInspectorOpen] = useState(false)
  const [activeView, setActiveView] = useState<AssistantView>(search.view || 'chat')
  const [statusFilter, setStatusFilter] = useState<'all' | 'active' | 'completed'>('all')

  const [mainSession, setMainSession] = useState<AgentChatSession | null>(null)
  const [ticketSessions, setTicketSessions] = useState<AgentChatSession[]>([])
  const [selectedSessionId, setSelectedSessionId] = useState<string | null>(search.session || null)
  const [activeSession, setActiveSession] = useState<AgentChatSession | null>(null)
  const [messages, setMessages] = useState<AgentChatMessage[]>([])
  const [trace, setTrace] = useState<TicketE2ETrace | null>(null)
  const [notifications, setNotifications] = useState<AssistantNotificationItem[]>([])
  const [unreadAlertsCount, setUnreadAlertsCount] = useState(0)
  const [playbooksCount, setPlaybooksCount] = useState(0)
  const [antipatternsCount, setAntipatternsCount] = useState(0)

  const [sessionsLoading, setSessionsLoading] = useState(true)
  const [detailLoading, setDetailLoading] = useState(false)
  const [sending, setSending] = useState(false)
  const [busyAction, setBusyAction] = useState(false)
  const [copiedMsgId, setCopiedMsgId] = useState<string | null>(null)
  const [quickOpen, setQuickOpen] = useState(false)
  const [draft, setDraft] = useState('')
  const [attachedImages, setAttachedImages] = useState<Array<{ name: string; base64: string; preview: string }>>([])

  const bottomRef = useRef<HTMLDivElement | null>(null)
  const composerRef = useRef<HTMLTextAreaElement | null>(null)
  const imageInputRef = useRef<HTMLInputElement | null>(null)

  const loadWorkspaceMeta = useCallback(async () => {
    try {
      const [sessRes, notifRes, pbRes, apRes] = await Promise.all([
        api.listAssistantSessions({ status_filter: statusFilter, limit: 80 }),
        api.listAssistantNotifications({ limit: 30 }),
        api.listSolutionKnowledge({ memory_type: 'solved_playbook', limit: 1 }),
        api.listSolutionKnowledge({ memory_type: 'failure_antipattern', limit: 1 }),
      ])
      setMainSession(sessRes.main_session)
      setTicketSessions(sessRes.ticket_sessions)
      setSelectedSessionId((prev) => prev || search.session || sessRes.main_session.id)
      setNotifications(notifRes.items)
      setUnreadAlertsCount(notifRes.unread_count)
      setPlaybooksCount(pbRes.total)
      setAntipatternsCount(apRes.total)
    } catch (err) {
      toast.error(err instanceof Error ? err.message : L('Failed to load workspace', 'تعذر تحميل المساعد'))
    } finally {
      setSessionsLoading(false)
    }
  }, [statusFilter, search.session])

  const loadSessionDetail = useCallback(async (sessionId: string) => {
    setDetailLoading(true)
    try {
      const res = await api.getAssistantSessionMessages(sessionId, { mark_read: true })
      setActiveSession(res.session)
      const cleanMessages =
        res.session.session_type === 'main'
          ? res.messages.filter((m) => m.message_kind !== 'notification' && m.message_kind !== 'daily_briefing')
          : res.messages
      setMessages(cleanMessages)
      setTrace(res.ticket_trace)
      setTicketSessions((prev) =>
        prev.map((s) => (s.id === res.session.id ? { ...s, unread_count: 0 } : s))
      )
    } catch (err) {
      toast.error(err instanceof Error ? err.message : L('Failed to load chat', 'تعذر تحميل المحادثة'))
    } finally {
      setDetailLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadWorkspaceMeta()
  }, [loadWorkspaceMeta, wsVersion])

  useEffect(() => {
    if (search.session) {
      setSelectedSessionId(search.session)
      setActiveView('chat')
    }
  }, [search.session])

  useEffect(() => {
    if (search.view) {
      setActiveView(search.view)
    }
  }, [search.view])

  useEffect(() => {
    if (selectedSessionId) {
      void loadSessionDetail(selectedSessionId)
    }
  }, [selectedSessionId, loadSessionDetail, wsVersion])

  useEffect(() => {
    if (activeView === 'chat') {
      bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
    }
  }, [messages.length, selectedSessionId, activeView])

  const handleSelectImages = async (files: FileList | null) => {
    if (!files || files.length === 0) return
    const next: Array<{ name: string; base64: string; preview: string }> = []
    for (const file of Array.from(files).slice(0, 2 - attachedImages.length)) {
      if (!file.type.startsWith('image/')) continue
      const dataUrl = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader()
        reader.onload = () => resolve(String(reader.result || ''))
        reader.onerror = () => reject(new Error('Failed to read image'))
        reader.readAsDataURL(file)
      })
      const base64 = dataUrl.includes(',') ? dataUrl.split(',')[1] : dataUrl
      if (base64) {
        next.push({ name: file.name, base64, preview: dataUrl })
      }
    }
    if (next.length > 0) {
      setAttachedImages((prev) => [...prev, ...next].slice(0, 2))
    }
    if (imageInputRef.current) {
      imageInputRef.current.value = ''
    }
  }

  const handleSend = async (overrideText?: string) => {
    const rawText = (overrideText ?? draft).trim()
    const imagesPayload = !overrideText && attachedImages.length > 0 ? attachedImages.map((img) => img.base64) : undefined
    const text = rawText || (imagesPayload ? L('Analyze the attached image cleanly.', 'حلل الصورة المرفقة واشرح المطلوب.') : '')
    const targetId = selectedSessionId || mainSession?.id
    if (!text || !targetId) return
    setSending(true)
    setQuickOpen(false)
    const prevImages = attachedImages
    if (!overrideText) {
      setDraft('')
      setAttachedImages([])
    }
    try {
      const res = await api.sendAssistantMessage(targetId, text, imagesPayload)
      setActiveSession(res.session)
      setMessages((prev) => [...prev, res.user_message, res.assistant_message])
      void loadWorkspaceMeta()
    } catch (err) {
      if (!overrideText) {
        setDraft(rawText)
        setAttachedImages(prevImages)
      }
      toast.error(err instanceof Error ? err.message : L('Failed to send message', 'تعذر إرسال الرسالة'))
    } finally {
      setSending(false)
    }
  }

  const handleRefreshBrief = async () => {
    if (!activeSession?.ticket_id) return
    setBusyAction(true)
    try {
      const res = await api.refreshTicketAssistantBrief(activeSession.ticket_id)
      setActiveSession(res.session)
      setMessages(res.messages)
      setTrace(res.ticket_trace)
      toast.success(L('Call guide refreshed', 'تم تحديث دليل المكالمة'))
    } catch (err) {
      toast.error(err instanceof Error ? err.message : L('Refresh failed', 'فشل التحديث'))
    } finally {
      setBusyAction(false)
    }
  }

  const handleGenerateBriefing = async () => {
    setBusyAction(true)
    try {
      await api.generateDailyBriefing()
      await loadWorkspaceMeta()
      toast.success(L('Daily briefing added to Notifications', 'تمت إضافة الملخص اليومي في الإشعارات'))
    } catch (err) {
      toast.error(err instanceof Error ? err.message : L('Briefing failed', 'تعذر إنشاء الملخص'))
    } finally {
      setBusyAction(false)
    }
  }

  const handleRunSweep = async () => {
    if (!isSupervisor) return
    setBusyAction(true)
    try {
      const res = await api.runObserverSweep()
      await loadWorkspaceMeta()
      toast.success(
        L(
          `Check completed (${res.emitted_count} new notification(s))`,
          `تم الفحص (${res.emitted_count} إشعار جديد)`
        )
      )
    } catch (err) {
      toast.error(err instanceof Error ? err.message : L('Check failed', 'تعذر الفحص'))
    } finally {
      setBusyAction(false)
    }
  }

  const handleMarkRead = async (notif: AssistantNotificationItem) => {
    if (notif.is_read) return
    try {
      const updated = await api.markNotificationRead(notif.id)
      setNotifications((prev) => prev.map((it) => (it.id === notif.id ? updated : it)))
      setUnreadAlertsCount((n) => Math.max(0, n - 1))
    } catch {
      // Ignore single read error
    }
  }

  const handleMarkAllRead = async () => {
    try {
      await api.markAllNotificationsRead()
      setNotifications((prev) => prev.map((it) => ({ ...it, is_read: true })))
      setUnreadAlertsCount(0)
    } catch (err) {
      toast.error(err instanceof Error ? err.message : L('Failed to update', 'فشل التحديث'))
    }
  }

  const handleCopyText = async (id: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text)
      setCopiedMsgId(id)
      window.setTimeout(() => setCopiedMsgId(null), 1500)
    } catch {
      // Clipboard may be restricted on HTTP
    }
  }

  const quickPrompts = activeSession?.ticket_id
    ? locale === 'ar'
      ? [
          'لخص لي حالة العميل والمكالمات السابقة',
          'العميل غاضب، اقترح جملة ترحيب هادئة',
          'ما الحلول الموثقة لحالات مشابهة؟',
        ]
      : [
          'Summarize this case and prior calls',
          'Customer is upset, write a calmer greeting',
          'What worked in similar resolved cases?',
        ]
    : isAdmin
      ? locale === 'ar'
        ? [
            'لخص لي أداء الأقسام الأربعة والمشرفين اليوم',
            'ما الأقسام التي لديها حالات متأخرة الآن؟',
            'رتب الأقسام من الأعلى إلى الأقل أداء اليوم',
          ]
        : [
            'Summarize performance across all 4 departments today',
            'Which departments have overdue callbacks right now?',
            'Rank departments by responsiveness and resolution rate',
          ]
      : isSupervisor
        ? locale === 'ar'
          ? [
              'لخص أداء موظفي فريقي اليوم وحالات كل موظف',
              'من في فريقي لديه حالات متأخرة عن الموعد؟',
              'رتب موظفي القسم حسب سرعة الاستجابة والحل',
            ]
          : [
              'Summarize my 5 team specialists and daily workload',
              'Who in my team has overdue callbacks right now?',
              'Rank specialists by speed and first-call resolution',
            ]
        : locale === 'ar'
          ? [
              'ما أهم الحالات التي يجب أن أبدأ بها الآن؟',
              'لخص حالاتي المفتوحة وقيد المتابعة اليوم',
              'ما أبرز الحلول المفيدة لحالاتي الحالية؟',
            ]
          : [
              'Which assigned cases should I call first?',
              'Summarize my open and follow-up cases today',
              'Show solution guides relevant to my queue',
            ]

  const headerTitle =
    activeView === 'routines'
      ? L('Alerts & Briefings', 'التنبيهات والملخصات')
      : activeView === 'skills'
        ? L('Solution Guides', 'دليل الحلول')
        : activeView === 'tools'
          ? L('Workspace Guide', 'دليل العمل')
          : activeView === 'memory'
            ? L('Learned History', 'سجل التعلم')
            : activeView === 'library'
              ? L('Call Archive', 'أرشيف المكالمات')
              : activeSession?.session_type === 'main'
                ? L('Main', 'المحادثة الرئيسية')
                : activeSession?.title || L('Main', 'المحادثة الرئيسية')

  return (
    <div className='flex h-[calc(100svh-4rem)] min-h-0 w-full overflow-hidden bg-background'>
      {!railCollapsed && (
        <AgentRail
          locale={locale}
          user={user}
          activeView={activeView}
          onSelectView={setActiveView}
          mainSession={mainSession}
          ticketSessions={ticketSessions}
          selectedSessionId={selectedSessionId}
          onSelectSession={(sid) => setSelectedSessionId(sid)}
          statusFilter={statusFilter}
          onStatusFilterChange={setStatusFilter}
          playbooksCount={playbooksCount}
          unreadAlertsCount={unreadAlertsCount}
          sessionsLoading={sessionsLoading}
          onCollapse={() => setRailCollapsed(true)}
          onFocusComposer={() => {
            window.setTimeout(() => composerRef.current?.focus(), 60)
          }}
        />
      )}

      {/* Main Stage */}
      <div className='flex min-w-0 flex-1 flex-col bg-background'>
        {/* Top Bar matching clean reference aesthetic */}
        <header className='flex h-12 shrink-0 items-center justify-between gap-3 border-b border-border px-4'>
          <div className='flex min-w-0 items-center gap-2.5'>
            {railCollapsed && (
              <Button
                type='button'
                variant='ghost'
                size='icon'
                className='size-8 text-muted-foreground hover:text-foreground'
                aria-label={L('Expand navigation rail', 'إظهار القائمة الجانبية')}
                onClick={() => setRailCollapsed(false)}
              >
                <PanelLeftOpen className='size-4' />
              </Button>
            )}
            <h1 className='truncate text-sm font-medium tracking-tight' dir='auto'>
              {headerTitle}
            </h1>
            {activeView === 'chat' && activeSession?.status === 'completed' && (
              <Badge variant='secondary' className='bg-status-success-bg text-status-success-fg text-xs'>
                {L('Completed', 'مكتملة')}
              </Badge>
            )}
          </div>

          <div className='flex shrink-0 items-center gap-1'>
            <Button
              type='button'
              variant='ghost'
              size='icon'
              disabled={busyAction}
              className='size-8 text-muted-foreground hover:text-foreground'
              title={
                activeSession?.ticket_id
                  ? L('Refresh call guide', 'تحديث دليل المكالمة')
                  : L('Send daily summary to Notifications', 'إرسال ملخص اليوم للإشعارات')
              }
              aria-label={
                activeSession?.ticket_id
                  ? L('Refresh call guide', 'تحديث دليل المكالمة')
                  : L('Send daily summary to Notifications', 'إرسال ملخص اليوم للإشعارات')
              }
              onClick={() => {
                if (activeSession?.ticket_id) {
                  void handleRefreshBrief()
                } else {
                  void handleGenerateBriefing()
                }
              }}
            >
              <FileText className='size-4' />
            </Button>

            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button
                  type='button'
                  variant='ghost'
                  size='icon'
                  className='size-8 text-muted-foreground hover:text-foreground'
                  aria-label={L('Assistant actions', 'خيارات المساعد')}
                >
                  <MoreHorizontal className='size-4' />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align='end' className='w-56 text-xs'>
                <DropdownMenuItem onClick={() => void handleGenerateBriefing()}>
                  <CalendarClock className='size-3.5' />
                  {L('Generate Daily Summary', 'إنشاء ملخص اليوم')}
                </DropdownMenuItem>
                {activeSession?.ticket_id && (
                  <>
                    <DropdownMenuItem onClick={() => void handleRefreshBrief()}>
                      <RefreshCw className='size-3.5' />
                      {L('Refresh Call Guide', 'تحديث دليل المكالمة')}
                    </DropdownMenuItem>
                    <DropdownMenuItem asChild>
                      <Link to='/tickets/$id' params={{ id: activeSession.ticket_id }}>
                        <GitBranch className='size-3.5' />
                        {L('Open Case Page', 'فتح صفحة الحالة')}
                      </Link>
                    </DropdownMenuItem>
                  </>
                )}
                {isSupervisor && (
                  <>
                    <DropdownMenuSeparator />
                    <DropdownMenuItem onClick={() => void handleRunSweep()}>
                      <Bell className='size-3.5' />
                      {L('Check Alerts Now', 'تحديث التنبيهات الآن')}
                    </DropdownMenuItem>
                  </>
                )}
              </DropdownMenuContent>
            </DropdownMenu>

            <Button
              type='button'
              variant={inspectorOpen ? 'secondary' : 'ghost'}
              size='icon'
              className='size-8 text-muted-foreground hover:text-foreground'
              title={L('Toggle details drawer', 'لوحة التفاصيل والتنبيهات')}
              aria-label={L('Toggle details drawer', 'لوحة التفاصيل والتنبيهات')}
              onClick={() => setInspectorOpen((v) => !v)}
            >
              <PanelRight className='size-4' />
            </Button>
          </div>
        </header>

        {/* Body */}
        {activeView === 'routines' ? (
          <div className='flex-1 overflow-y-auto'>
            <RoutinesView
              locale={locale}
              isSupervisor={isSupervisor}
              notifications={notifications}
              busy={busyAction}
              onGenerateBriefing={() => void handleGenerateBriefing()}
              onRunSweep={() => void handleRunSweep()}
              onMarkRead={(n) => void handleMarkRead(n)}
              onMarkAllRead={() => void handleMarkAllRead()}
            />
          </div>
        ) : activeView === 'skills' ? (
          <div className='flex-1 overflow-y-auto'>
            <SkillsView locale={locale} />
          </div>
        ) : activeView === 'tools' ? (
          <div className='flex-1 overflow-y-auto'>
            <ToolsView locale={locale} isSupervisor={isSupervisor} />
          </div>
        ) : activeView === 'memory' ? (
          <div className='flex-1 overflow-y-auto'>
            <MemoryView
              locale={locale}
              isSupervisor={isSupervisor}
              playbooksCount={playbooksCount}
              antipatternsCount={antipatternsCount}
            />
          </div>
        ) : activeView === 'library' ? (
          <div className='flex-1 overflow-y-auto'>
            <LibraryView locale={locale} />
          </div>
        ) : (
          <>
            {/* Clean Reference-Style Conversation Bubbles Stream */}
            <div className='flex-1 overflow-y-auto'>
              <div className='mx-auto flex w-full max-w-3xl flex-col gap-5 px-6 py-8'>
                {detailLoading && messages.length === 0 ? (
                  <div className='flex items-center justify-center gap-2 py-20 text-sm text-muted-foreground'>
                    <Loader2 className='size-4 animate-spin' />
                    {L('Loading conversation...', 'جاري تحميل المحادثة...')}
                  </div>
                ) : messages.length === 0 ? (
                  <div className='flex flex-col items-center justify-center gap-4 py-16 text-center'>
                    <span className='inline-flex size-11 items-center justify-center rounded-xl border border-border bg-surface-1 text-foreground'>
                      <Bot className='size-5' />
                    </span>
                    <div className='space-y-1.5'>
                      <h2 className='text-lg font-semibold'>
                        {isAdmin
                          ? L('Operations Assistant', 'مساعد إدارة العمليات والأقسام')
                          : isSupervisor
                            ? L('Team Supervisor Assistant', 'مساعد مشرف القسم')
                            : L('Care Specialist Assistant', 'المساعد الشخصي للموظف')}
                      </h2>
                      <p className='max-w-lg text-sm leading-relaxed text-muted-foreground'>
                        {isAdmin
                          ? L(
                              'Ask about any department, supervisor response speed, overdue callbacks, or daily trends.',
                              'اسألني عن أداء أي قسم، سرعة استجابة المشرفين والفرق، أو الحالات المتأخرة اليوم.'
                            )
                          : isSupervisor
                            ? L(
                                'Ask about your 5 specialists, daily resolved cases, response speeds, and open follow-ups.',
                                'اسألني عن أداء موظفي قسمك الخمسة، حالات اليوم، سرعة الاستجابة، والمتابعات المفتوحة.'
                              )
                            : L(
                                'Ask any general question here, or open Copilot inside a case to start its focused side chat.',
                                'اسأل أي سؤال عام هنا، أو افتح المساعد داخل أي حالة لبدء محادثتها الجانبية المخصصة.'
                              )}
                      </p>
                    </div>
                    <div className='flex max-w-xl flex-wrap items-center justify-center gap-2 pt-2'>
                      {quickPrompts.map((prompt) => (
                        <button
                          key={prompt}
                          type='button'
                          onClick={() => void handleSend(prompt)}
                          className='rounded-lg border border-border bg-surface-1 px-3 py-1.5 text-xs text-foreground transition-colors hover:bg-surface-2'
                        >
                          {prompt}
                        </button>
                      ))}
                    </div>
                  </div>
                ) : (
                  messages.map((msg) => {
                    return (
                      <div key={msg.id} className='space-y-3'>
                        {msg.role === 'user' ? (
                          <div className='flex justify-end'>
                            <div
                              className='max-w-[78%] rounded-2xl rounded-ee-xs bg-[var(--chat-user-bg)] px-4 py-2 text-sm leading-relaxed text-[var(--chat-user-fg)] whitespace-pre-wrap shadow-xs'
                              dir='auto'
                            >
                              {msg.content}
                            </div>
                          </div>
                        ) : (msg.message_kind === 'prewarm_brief' || msg.message_kind === 'retry_brief') &&
                          msg.structured_json ? (
                          <div className='max-w-[92%] space-y-2.5'>
                            <CopilotBriefCard
                              brief={msg.structured_json as CopilotBrief}
                              citations={msg.citations}
                              locale={locale}
                            />
                            <div className='flex flex-wrap items-center gap-2 text-xs text-muted-foreground tabular-nums'>
                              <span className='inline-flex items-center gap-1 font-medium text-[#00C853]'>
                                <Check className='size-3.5' />
                                {L('Task completed', 'اكتمل التحليل')}
                              </span>
                              <span>|</span>
                              <span>{formatUtcTimestamp(msg.created_at, locale)}</span>
                            </div>
                          </div>
                        ) : msg.message_kind === 'farewell' ? (
                          <div className='max-w-[88%] space-y-2 text-sm leading-relaxed'>
                            <span className='svr-tag inline-flex items-center gap-1 rounded-md bg-[#00C853] px-2 py-0.5 text-[11px] font-semibold text-white'>
                              <CheckCircle2 className='size-3' />
                              {L('Case Resolved', 'تم حل الحالة')}
                            </span>
                            <p className='whitespace-pre-wrap text-foreground' dir='auto'>
                              {msg.content}
                            </p>
                            <div className='flex items-center gap-2 text-xs text-muted-foreground tabular-nums'>
                              <span>{formatUtcTimestamp(msg.created_at, locale)}</span>
                            </div>
                          </div>
                        ) : (
                          <div className='max-w-[88%] space-y-2.5'>
                            <ChatMarkdown content={msg.content} />
                            {msg.citations.length > 0 && (
                              <div className='flex flex-wrap gap-1.5 pt-1'>
                                {msg.citations.slice(0, 4).map((c, idx) =>
                                  c.source_ticket_id ? (
                                    <Link
                                      key={idx}
                                      to='/tickets/$id'
                                      params={{ id: c.source_ticket_id }}
                                      className='svr-tag inline-flex items-center rounded-md bg-[#37474F] px-2 py-0.5 text-[11px] font-semibold text-white hover:opacity-90'
                                    >
                                      {c.label || `#${c.source_ticket_id.slice(0, 4).toUpperCase()}`}
                                    </Link>
                                  ) : null
                                )}
                              </div>
                            )}
                            <div className='flex flex-wrap items-center gap-2 text-xs text-muted-foreground tabular-nums'>
                              <span className='inline-flex items-center gap-1 font-medium text-[#00C853]'>
                                <Check className='size-3.5' />
                                {L('Completed', 'تم التنفيذ')}
                              </span>
                              <span>|</span>
                              <button
                                type='button'
                                onClick={() => void handleCopyText(msg.id, msg.content)}
                                className='inline-flex items-center gap-1 rounded px-1 py-0.5 text-muted-foreground transition-colors hover:bg-accent hover:text-foreground'
                                aria-label={L('Copy reply', 'نسخ الرد')}
                                title={L('Copy reply', 'نسخ الرد')}
                              >
                                {copiedMsgId === msg.id ? (
                                  <Check className='size-3 text-[#00C853]' />
                                ) : (
                                  <Copy className='size-3' />
                                )}
                              </button>
                              <span className='inline-flex items-center gap-1'>
                                <Clock className='size-3' />
                                {formatUtcTimestamp(msg.created_at, locale)}
                              </span>
                            </div>
                          </div>
                        )}
                      </div>
                    )
                  })
                )}
                <div ref={bottomRef} />
              </div>
            </div>

            {/* MuseWork-style Rounded Bottom Composer with Multimodal + Attachment & Quick Prompts */}
            <div className='mx-auto w-full max-w-3xl shrink-0 px-6 pt-2 pb-5'>
              <form
                className='rounded-2xl border border-border bg-card px-4 py-3 shadow-xs focus-within:border-foreground/30'
                onSubmit={(e) => {
                  e.preventDefault()
                  void handleSend()
                }}
              >
                {attachedImages.length > 0 && (
                  <div className='mb-2 flex flex-wrap gap-2'>
                    {attachedImages.map((img, idx) => (
                      <div
                        key={idx}
                        className='flex items-center gap-2 rounded-lg border border-border bg-muted/60 px-2 py-1 text-xs'
                      >
                        <img src={img.preview} alt={img.name} className='size-6 rounded object-cover' />
                        <span className='max-w-32 truncate'>{img.name}</span>
                        <button
                          type='button'
                          aria-label={L('Remove image', 'حذف الصورة')}
                          onClick={() =>
                            setAttachedImages((prev) => prev.filter((_, i) => i !== idx))
                          }
                          className='text-muted-foreground hover:text-foreground'
                        >
                          <X className='size-3.5' />
                        </button>
                      </div>
                    ))}
                  </div>
                )}

                <textarea
                  ref={composerRef}
                  value={draft}
                  onChange={(e) => setDraft(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !e.shiftKey) {
                      e.preventDefault()
                      void handleSend()
                    }
                  }}
                  rows={2}
                  aria-label={L('Ask SVR Copilot', 'اسأل المساعد الذكي')}
                  placeholder={L('Ask SVR Copilot...', 'اسأل المساعد الذكي...')}
                  className='max-h-36 min-h-[44px] w-full resize-none bg-transparent text-sm leading-relaxed text-foreground placeholder:text-muted-foreground focus:outline-none'
                  dir='auto'
                />

                <div className='mt-2 flex items-center justify-between gap-2'>
                  <div className='flex items-center gap-1'>
                    <input
                      ref={imageInputRef}
                      type='file'
                      accept='image/png,image/jpeg,image/webp'
                      multiple
                      className='hidden'
                      aria-label={L('Attach image', 'إرفاق صورة')}
                      onChange={(e) => void handleSelectImages(e.target.files)}
                    />
                    <Button
                      type='button'
                      variant='ghost'
                      size='icon'
                      className='size-7 rounded-full text-muted-foreground hover:text-foreground'
                      title={L('Attach screenshot or image', 'إرفاق صورة أو لقطة شاشة')}
                      aria-label={L('Attach image', 'إرفاق صورة')}
                      onClick={() => imageInputRef.current?.click()}
                    >
                      <ImagePlus className='size-4' />
                    </Button>

                    <Popover open={quickOpen} onOpenChange={setQuickOpen}>
                      <PopoverTrigger asChild>
                        <Button
                          type='button'
                          variant='ghost'
                          size='icon'
                          className='size-7 rounded-full text-muted-foreground hover:text-foreground'
                          title={L('Suggested questions', 'أسئلة مقترحة')}
                          aria-label={L('Suggested questions', 'أسئلة مقترحة')}
                        >
                          <Plus className='size-4' />
                        </Button>
                      </PopoverTrigger>
                      <PopoverContent align='start' className='w-72 p-1.5'>
                        <div className='px-2 py-1 text-xs font-medium text-muted-foreground'>
                          {L('Suggested Questions', 'أسئلة مقترحة')}
                        </div>
                        {quickPrompts.map((qp, idx) => (
                          <button
                            key={idx}
                            type='button'
                            onClick={() => void handleSend(qp)}
                            className='w-full rounded-md px-2.5 py-1.5 text-start text-xs transition-colors hover:bg-muted'
                            dir='auto'
                          >
                            {qp}
                          </button>
                        ))}
                      </PopoverContent>
                    </Popover>
                  </div>

                  <div className='flex items-center gap-2.5'>
                    <span className='hidden items-center gap-1 text-xs text-muted-foreground sm:inline-flex'>
                      <Sparkles className='size-3 text-[#01D6D0]' />
                      Gemma 3 4B · Multimodal
                    </span>
                    <Button
                      type='submit'
                      size='icon'
                      disabled={sending || (!draft.trim() && attachedImages.length === 0)}
                      aria-label={L('Send message', 'إرسال')}
                      className='size-8 shrink-0 rounded-full bg-[#01D6D0] text-[#01494F] hover:bg-[#01D6D0]/90 disabled:bg-muted disabled:text-muted-foreground'
                    >
                      {sending ? (
                        <Loader2 className='size-4 animate-spin' />
                      ) : (
                        <ArrowUp className='size-4' />
                      )}
                    </Button>
                  </div>
                </div>
              </form>
            </div>
          </>
        )}
      </div>

      {/* Collapsible Right Context Drawer */}
      {inspectorOpen && (
        <AgentInspector
          locale={locale}
          activeSession={activeSession}
          trace={trace}
          notifications={notifications}
          onClose={() => setInspectorOpen(false)}
          onMarkRead={(n) => void handleMarkRead(n)}
          onMarkAllRead={() => void handleMarkAllRead()}
        />
      )}
    </div>
  )
}
