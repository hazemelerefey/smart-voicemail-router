import { useState } from 'react'
import {
  Brain,
  Check,
  ChevronDown,
  ChevronRight,
  Download,
  FileCode2,
  FileSpreadsheet,
  FileText,
  Loader2,
  Wrench,
} from 'lucide-react'
import { SVR_TAG_BASE } from '@/components/svr/status-badges'
import type { Locale } from '@/lib/i18n'
import type { AgentArtifactFile, AgentTracePayload, AgentTraceStep } from '@/lib/types'

function formatDurationSeconds(ms: number, locale: Locale): string {
  const secs = Math.max(0.1, ms / 1000)
  const str = secs < 10 ? secs.toFixed(1) : Math.round(secs).toString()
  return locale === 'ar' ? `${str} ث` : `${str}s`
}

function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 B'
  if (bytes < 1024) return `${bytes} B`
  return `${(bytes / 1024).toFixed(1)} KB`
}

function stepIcon(kind: AgentTraceStep['kind'], status: AgentTraceStep['status']) {
  if (status === 'running') {
    return <Loader2 className='size-3.5 shrink-0 animate-spin text-[#2979FF]' />
  }
  if (kind === 'tool') {
    return <Wrench className='size-3.5 shrink-0 text-muted-foreground' />
  }
  if (kind === 'artifact') {
    return <FileText className='size-3.5 shrink-0 text-muted-foreground' />
  }
  return <Brain className='size-3.5 shrink-0 text-muted-foreground' />
}

/**
 * Collapsible Antigravity-style multi-step thinking and tool-call trace block.
 */
export function AgentTracePanel({
  trace,
  isStreaming = false,
  liveElapsedMs = 0,
  locale,
}: {
  trace: AgentTracePayload
  isStreaming?: boolean
  liveElapsedMs?: number
  locale: Locale
}) {
  const [expanded, setExpanded] = useState(isStreaming)
  const L = (en: string, ar: string) => (locale === 'ar' ? ar : en)

  const steps = trace.steps || []
  if (steps.length === 0 && !isStreaming) return null

  const displayMs = isStreaming ? Math.max(100, liveElapsedMs) : Math.max(100, trace.total_ms || trace.thinking_ms || 100)
  const doneCount = steps.filter((s) => s.status === 'done').length

  return (
    <div className='rounded-xl border border-border bg-surface-1/70 text-xs'>
      <button
        type='button'
        onClick={() => setExpanded((v) => !v)}
        aria-expanded={expanded}
        className='flex w-full items-center justify-between gap-2 px-3 py-2 text-start transition-colors hover:bg-surface-2/60'
      >
        <div className='flex min-w-0 items-center gap-2'>
          {isStreaming ? (
            <Loader2 className='size-3.5 shrink-0 animate-spin text-[#2979FF]' />
          ) : (
            <Brain className='size-3.5 shrink-0 text-[#2979FF]' />
          )}
          <span className='font-medium text-foreground tabular-nums'>
            {isStreaming
              ? L(
                  `Thinking... ${formatDurationSeconds(displayMs, locale)}`,
                  `بيفكر دلوقتي... ${formatDurationSeconds(displayMs, locale)}`
                )
              : L(
                  `Thought for ${formatDurationSeconds(displayMs, locale)}`,
                  `فكر لمدة ${formatDurationSeconds(displayMs, locale)}`
                )}
          </span>
          {steps.length > 0 && (
            <span className='text-[11px] text-muted-foreground tabular-nums'>
              {isStreaming
                ? L(`(${doneCount}/${steps.length} steps)`, `(${doneCount}/${steps.length} خطوات)`)
                : L(`· ${steps.length} steps`, `· ${steps.length} خطوات`)}
            </span>
          )}
        </div>
        {expanded ? (
          <ChevronDown className='size-3.5 shrink-0 text-muted-foreground' />
        ) : (
          <ChevronRight className='size-3.5 shrink-0 text-muted-foreground rtl:rotate-180' />
        )}
      </button>

      {expanded && steps.length > 0 && (
        <div className='space-y-1.5 border-t border-border/70 px-3 py-2.5'>
          {steps.map((st) => (
            <div key={st.id} className='flex items-start justify-between gap-2'>
              <div className='flex min-w-0 items-start gap-2'>
                <span className='mt-0.5'>{stepIcon(st.kind, st.status)}</span>
                <div className='min-w-0'>
                  <span className='font-medium text-foreground' dir='auto'>
                    {st.title}
                  </span>
                  {st.detail && (
                    <span className='ms-1.5 text-[11px] text-muted-foreground' dir='auto'>
                      ({st.detail})
                    </span>
                  )}
                </div>
              </div>
              <div className='flex shrink-0 items-center gap-1 text-[11px] text-muted-foreground tabular-nums'>
                {st.status === 'done' && (
                  <>
                    <Check className='size-3 text-[#2979FF]' />
                    <span>{formatDurationSeconds(st.duration_ms || 100, locale)}</span>
                  </>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

function artifactIcon(mime: string, filename: string) {
  const lower = `${mime} ${filename}`.toLowerCase()
  if (lower.includes('csv') || lower.includes('sheet')) {
    return <FileSpreadsheet className='size-4 shrink-0 text-muted-foreground' />
  }
  if (lower.includes('json')) {
    return <FileCode2 className='size-4 shrink-0 text-muted-foreground' />
  }
  return <FileText className='size-4 shrink-0 text-muted-foreground' />
}

function artifactTagLabel(mime: string, filename: string): string {
  const lower = `${mime} ${filename}`.toLowerCase()
  if (lower.includes('csv')) return 'CSV'
  if (lower.includes('json')) return 'JSON'
  if (lower.includes('markdown') || filename.endsWith('.md')) return 'MD'
  return 'FILE'
}

/**
 * Downloadable file cards emitted when the AI Copilot builds a structured report or export.
 */
export function AgentArtifactCards({
  artifacts,
  locale,
}: {
  artifacts: AgentArtifactFile[]
  locale: Locale
}) {
  const L = (en: string, ar: string) => (locale === 'ar' ? ar : en)
  if (!artifacts || artifacts.length === 0) return null

  const triggerDownload = (art: AgentArtifactFile) => {
    const bom = art.mime_type.includes('csv') ? '\uFEFF' : ''
    const blob = new Blob([bom + art.content], { type: `${art.mime_type};charset=utf-8` })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = art.filename
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  return (
    <div className='grid gap-2 sm:grid-cols-2'>
      {artifacts.map((art) => (
        <div
          key={art.id}
          className='flex items-center justify-between gap-3 rounded-xl border border-border bg-card px-3 py-2.5 shadow-xs'
        >
          <div className='flex min-w-0 items-center gap-2.5'>
            {artifactIcon(art.mime_type, art.filename)}
            <div className='min-w-0'>
              <div className='flex items-center gap-1.5'>
                <span className='truncate text-xs font-semibold text-foreground' dir='auto'>
                  {art.title || art.filename}
                </span>
                <span className={`${SVR_TAG_BASE} bg-[#2979FF] px-1.5 py-0 text-[10px]`}>
                  {artifactTagLabel(art.mime_type, art.filename)}
                </span>
              </div>
              <div className='truncate font-mono text-[11px] text-muted-foreground tabular-nums'>
                {art.filename} · {formatBytes(art.size_bytes)}
              </div>
            </div>
          </div>

          <button
            type='button'
            onClick={() => triggerDownload(art)}
            className='inline-flex shrink-0 items-center gap-1 rounded-lg border border-border bg-surface-1 px-2.5 py-1 text-xs font-medium text-foreground transition-colors hover:bg-surface-2'
            aria-label={L(`Download ${art.filename}`, `تحميل ${art.filename}`)}
          >
            <Download className='size-3.5 text-muted-foreground' />
            <span>{L('Download', 'تحميل')}</span>
          </button>
        </div>
      ))}
    </div>
  )
}
