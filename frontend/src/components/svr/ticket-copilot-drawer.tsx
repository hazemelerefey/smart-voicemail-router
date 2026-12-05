import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from '@tanstack/react-router'
import {
  Bot,
  CheckCircle2,
  ExternalLink,
  Loader2,
  RefreshCw,
  Send,
  Sparkles,
} from 'lucide-react'
import { toast } from 'sonner'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { ChatMarkdown } from '@/components/svr/chat-markdown'
import { CopilotBriefCard } from '@/components/svr/copilot-brief-card'
import { SVR_TAG_BASE } from '@/components/svr/status-badges'
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from '@/components/ui/sheet'
import { Textarea } from '@/components/ui/textarea'
import { api } from '@/lib/api'
import { type Locale } from '@/lib/i18n'
import { formatUtcTimestamp } from '@/lib/taxonomy'
import type {
  AgentChatMessage,
  AgentChatSession,
  CopilotBrief,
  TicketDetail,
} from '@/lib/types'

interface TicketCopilotDrawerProps {
  ticket: TicketDetail
  locale: Locale
  wsVersion: number
}

export function TicketCopilotDrawer({ ticket, locale, wsVersion }: TicketCopilotDrawerProps) {
  const L = (en: string, ar: string) => (locale === 'ar' ? ar : en)
  const [open, setOpen] = useState(false)
  const [session, setSession] = useState<AgentChatSession | null>(null)
  const [messages, setMessages] = useState<AgentChatMessage[]>([])
  const [loading, setLoading] = useState(false)
  const [refreshing, setRefreshing] = useState(false)
  const [sending, setSending] = useState(false)
  const [draft, setDraft] = useState('')
  const bottomRef = useRef<HTMLDivElement | null>(null)

  const loadSession = useCallback(
    async (markRead: boolean) => {
      setLoading(true)
      try {
        const res = await api.getTicketAssistantSession(ticket.id, { mark_read: markRead })
        setSession(res.session)
        setMessages(res.messages)
      } catch {
        // Ignore silent preload failure (e.g. insufficient permission or transitional ticket)
      } finally {
        setLoading(false)
      }
    },
    [ticket.id]
  )

  // Pre-warm/fetch automatically before the specialist clicks the icon
  useEffect(() => {
    void loadSession(open)
  }, [loadSession, open, ticket.status, ticket.callback_attempts_count, wsVersion])

  useEffect(() => {
    if (open) {
      bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
    }
  }, [open, messages.length])

  const handleRefreshBrief = async () => {
    setRefreshing(true)
    try {
      const res = await api.refreshTicketAssistantBrief(ticket.id)
      setSession(res.session)
      setMessages(res.messages)
      toast.success(L('Copilot brief refreshed', 'تم تحديث ملخص المساعد الذكي'))
    } catch (err) {
      toast.error(err instanceof Error ? err.message : L('Refresh failed', 'فشل التحديث'))
    } finally {
      setRefreshing(false)
    }
  }

  const handleSend = async (overrideText?: string) => {
    const text = (overrideText ?? draft).trim()
    if (!text || !session) return
    setSending(true)
    if (!overrideText) setDraft('')
    try {
      const res = await api.sendAssistantMessage(session.id, text)
      setSession(res.session)
      setMessages((prev) => [...prev, res.user_message, res.assistant_message])
    } catch (err) {
      if (!overrideText) setDraft(text)
      toast.error(err instanceof Error ? err.message : L('Failed to send message', 'تعذر إرسال الرسالة'))
    } finally {
      setSending(false)
    }
  }

  const isCompleted = session?.status === 'completed' || ticket.status === 'resolved'
  const isReady = session?.prewarm_status === 'ready'
  const unread = session?.unread_count ?? 0

  const quickPrompts =
    locale === 'ar'
      ? [
          'لخص لي حالة التذكرة ومكالماتها السابقة',
          'العميل متوتر، صغ افتتاحية أكثر هدوءا',
          'ما هي أسباب فشل الحالات المشابهة؟',
        ]
      : [
          'Trace prior calls & root cause',
          'Customer is upset, softer intro',
          'What failed in similar cases?',
        ]

  return (
    <>
      <Button
        type='button'
        size='lg'
        onClick={() => setOpen(true)}
        aria-label={L('Open AI Copilot Drawer', 'فتح نافذة المساعد الذكي')}
        className='fixed bottom-5 end-5 z-40 h-12 gap-2.5 rounded-full px-4 shadow-lg'
      >
        <div className='relative flex items-center'>
          <Bot className='size-5' />
          {isReady && (
            <span
              className='absolute -end-1 -top-1 size-2.5 rounded-full border-2 border-primary bg-emerald-400'
              title={L('Brief ready', 'الملخص جاهز')}
            />
          )}
        </div>
        <span className='font-medium'>{L('AI Copilot', 'المساعد الذكي')}</span>
        {unread > 0 && (
          <Badge variant='secondary' className='h-5 min-w-5 justify-center rounded-full px-1.5 text-xs tabular-nums'>
            {unread}
          </Badge>
        )}
      </Button>

      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent side='right' className='flex w-full flex-col gap-0 p-0 sm:max-w-[470px]'>
          <SheetHeader className='border-b bg-muted/30 px-4 py-3.5 pe-11'>
            <div className='flex items-center justify-between gap-2'>
              <div className='flex items-center gap-2'>
                <Bot className='size-4 text-primary' />
                <SheetTitle className='text-base'>
                  {session?.title || `${L('Ticket', 'تذكرة')} #${ticket.id.slice(0, 8)}`}
                </SheetTitle>
              </div>
              <div className='flex items-center gap-1'>
                {isCompleted ? (
                  <Badge variant='secondary' className='gap-1 bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'>
                    <CheckCircle2 className='size-3' />
                    {L('Completed', 'مكتملة')}
                  </Badge>
                ) : isReady ? (
                  <Badge variant='secondary' className='gap-1'>
                    <Sparkles className='size-3 text-emerald-500' />
                    {L('Ready', 'جاهز')}
                  </Badge>
                ) : null}
              </div>
            </div>
            <SheetDescription className='flex flex-wrap items-center justify-between gap-2 text-xs'>
              <span>
                {L(
                  'Read-only copilot pre-warmed from solved playbooks & call history',
                  'مساعد للقراءة فقط مجهز مسبقا من تجارب الحل السابقة وسجل المكالمات'
                )}
              </span>
              <div className='flex items-center gap-1.5'>
                <Button
                  type='button'
                  variant='ghost'
                  size='sm'
                  className='h-7 px-2 text-xs'
                  disabled={refreshing}
                  onClick={() => void handleRefreshBrief()}
                >
                  <RefreshCw className={`size-3 ${refreshing ? 'animate-spin' : ''}`} />
                  {L('Refresh', 'تحديث')}
                </Button>
                <Link
                  to='/assistant'
                  search={{ session: session?.id }}
                  className='inline-flex h-7 items-center gap-1 rounded px-2 text-xs font-medium text-primary hover:bg-muted'
                >
                  {L('Full View', 'صفحة المساعد')}
                  <ExternalLink className='size-3' />
                </Link>
              </div>
            </SheetDescription>
          </SheetHeader>

          <div className='flex-1 space-y-3 overflow-y-auto p-4'>
            {loading && messages.length === 0 ? (
              <div className='flex items-center justify-center gap-2 py-10 text-xs text-muted-foreground'>
                <Loader2 className='size-4 animate-spin' />
                {L('Preparing pre-call brief...', 'جاري تجهيز ملخص ما قبل المكالمة...')}
              </div>
            ) : messages.length === 0 ? (
              <div className='rounded-lg border border-dashed p-5 text-center text-xs text-muted-foreground'>
                {L(
                  'No messages yet. Click Refresh to generate a pre-call brief.',
                  'لا توجد رسائل بعد. اضغط تحديث لتجهيز ملخص ما قبل المكالمة.'
                )}
              </div>
            ) : (
              messages.map((msg) => {
                if (
                  (msg.message_kind === 'prewarm_brief' || msg.message_kind === 'retry_brief') &&
                  msg.structured_json
                ) {
                  return (
                    <div key={msg.id} className='space-y-1'>
                      <CopilotBriefCard
                        brief={msg.structured_json as CopilotBrief}
                        citations={msg.citations}
                        locale={locale}
                      />
                      <div className='px-1 text-xs text-muted-foreground'>
                        {formatUtcTimestamp(msg.created_at, locale)}
                      </div>
                    </div>
                  )
                }

                if (msg.message_kind === 'farewell') {
                  return (
                    <div key={msg.id} className='space-y-2 text-xs leading-relaxed'>
                      <span className={`${SVR_TAG_BASE} bg-[#00C853]`}>
                        <CheckCircle2 className='size-3' />
                        <span>{L('Ticket Resolved & Session Closed', 'تم حل التذكرة وإغلاق الجلسة')}</span>
                      </span>
                      <p className='whitespace-pre-wrap text-foreground' dir='auto'>
                        {msg.content}
                      </p>
                    </div>
                  )
                }

                const isUser = msg.role === 'user'
                return (
                  <div
                    key={msg.id}
                    className={`flex flex-col ${isUser ? 'items-end' : 'items-start'}`}
                  >
                    {isUser ? (
                      <div
                        className='max-w-[88%] rounded-2xl rounded-ee-xs bg-[var(--chat-user-bg)] px-3.5 py-2 text-xs leading-relaxed text-[var(--chat-user-fg)] whitespace-pre-wrap'
                        dir='auto'
                      >
                        {msg.content}
                      </div>
                    ) : (
                      <div className='max-w-[94%] text-xs'>
                        <ChatMarkdown content={msg.content} />
                      </div>
                    )}
                    <span className='mt-1 px-1 text-xs text-muted-foreground tabular-nums'>
                      {formatUtcTimestamp(msg.created_at, locale)}
                    </span>
                  </div>
                )
              })
            )}
            <div ref={bottomRef} />
          </div>

          <div className='border-t bg-background p-3'>
            <div className='mb-2 flex flex-wrap gap-1.5'>
              {quickPrompts.map((qp, idx) => (
                <button
                  key={idx}
                  type='button'
                  disabled={sending || !session}
                  onClick={() => void handleSend(qp)}
                  className='rounded-full border bg-muted/50 px-2.5 py-1 text-[11px] font-medium text-foreground/85 transition hover:bg-muted disabled:opacity-50'
                >
                  {qp}
                </button>
              ))}
            </div>
            <form
              className='flex items-end gap-2'
              onSubmit={(e) => {
                e.preventDefault()
                void handleSend()
              }}
            >
              <Textarea
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault()
                    void handleSend()
                  }
                }}
                rows={2}
                placeholder={L(
                  'Ask the copilot about this ticket or similar cases...',
                  'اسأل المساعد الذكي عن هذه التذكرة أو الحالات المشابهة...'
                )}
                className='min-h-[52px] resize-none text-xs'
              />
              <Button
                type='submit'
                size='icon'
                disabled={sending || !draft.trim() || !session}
                aria-label={L('Send message', 'إرسال رسالة')}
              >
                {sending ? <Loader2 className='size-4 animate-spin' /> : <Send className='size-4' />}
              </Button>
            </form>
          </div>
        </SheetContent>
      </Sheet>
    </>
  )
}
