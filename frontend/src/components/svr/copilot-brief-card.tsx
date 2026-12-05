import { useState } from 'react'
import { Link } from '@tanstack/react-router'
import {
  AlertTriangle,
  BookOpen,
  Check,
  CheckCircle2,
  Copy,
  Sparkles,
} from 'lucide-react'
import { SVR_TAG_BASE } from '@/components/svr/status-badges'
import { Button } from '@/components/ui/button'
import type { Locale } from '@/lib/i18n'
import type { CopilotBrief, CopilotBriefCitation } from '@/lib/types'

interface CopilotBriefCardProps {
  brief: CopilotBrief
  citations?: CopilotBriefCitation[]
  locale: Locale
}

export function CopilotBriefCard({ brief, citations = [], locale }: CopilotBriefCardProps) {
  const [copiedIntro, setCopiedIntro] = useState(false)
  const L = (en: string, ar: string) => (locale === 'ar' ? ar : en)

  const handleCopyIntro = async () => {
    if (!brief.intro) return
    try {
      await navigator.clipboard.writeText(brief.intro)
      setCopiedIntro(true)
      window.setTimeout(() => setCopiedIntro(false), 1800)
    } catch {
      // Clipboard API may be restricted in non-HTTPS contexts
    }
  }

  const isRetry = brief.mode === 'retry_brief'
  const matched = Boolean(brief.matched_playbook)
  const questions = Array.isArray(brief.questions) ? brief.questions : []
  const steps = Array.isArray(brief.steps) ? brief.steps : []
  const warnings = Array.isArray(brief.warnings) ? brief.warnings : []

  return (
    <div className='space-y-4 text-sm leading-relaxed'>
      <div className='flex flex-wrap items-center gap-2'>
        <span
          className={`${SVR_TAG_BASE} ${
            isRetry ? 'bg-[#EF6C00]' : matched ? 'bg-[#00C853]' : 'bg-[#2979FF]'
          }`}
        >
          {isRetry ? (
            <AlertTriangle className='size-3' />
          ) : matched ? (
            <CheckCircle2 className='size-3' />
          ) : (
            <Sparkles className='size-3' />
          )}
          {isRetry
            ? L('Follow-Up Retry Brief', 'ملخص محاولة المتابعة')
            : matched
              ? L('Solved Playbook Match', 'تطابق مع حل سابق ناجح')
              : L('Discovery Call Guide', 'دليل استكشاف أولي')}
        </span>
        {brief.confidence_note && (
          <span className='text-xs text-muted-foreground' dir='auto'>
            {brief.confidence_note}
          </span>
        )}
      </div>

      {brief.intro && (
        <div className='space-y-1.5'>
          <div className='flex items-center gap-2'>
            <span className={`${SVR_TAG_BASE} bg-[#00BFA5]`}>
              {L('Opening Greeting', 'جملة الافتتاح')}
            </span>
            <Button
              type='button'
              variant='ghost'
              size='sm'
              className='h-6 px-2 text-xs text-muted-foreground hover:text-foreground'
              onClick={() => void handleCopyIntro()}
            >
              {copiedIntro ? <Check className='size-3 text-[#00C853]' /> : <Copy className='size-3' />}
              {copiedIntro ? L('Copied', 'تم النسخ') : L('Copy', 'نسخ')}
            </Button>
          </div>
          <p className='text-sm leading-relaxed text-foreground' dir='auto'>
            {brief.intro}
          </p>
        </div>
      )}

      {questions.length > 0 && (
        <div className='space-y-1.5'>
          <span className={`${SVR_TAG_BASE} bg-[#2979FF]`}>
            {L('Questions to Ask', 'أسئلة الفحص والتشخيص')}
          </span>
          <div className='space-y-1 text-sm text-foreground/90'>
            {questions.map((q, idx) => (
              <p key={idx} dir='auto'>
                {idx + 1}. {q}
              </p>
            ))}
          </div>
        </div>
      )}

      {steps.length > 0 && (
        <div className='space-y-1.5'>
          <span className={`${SVR_TAG_BASE} bg-[#00C853]`}>
            {L('Resolution Steps', 'خطوات الحل المقترحة')}
          </span>
          <div className='space-y-1 text-sm text-foreground/90'>
            {steps.map((s, idx) => (
              <p key={idx} dir='auto'>
                {idx + 1}. {s}
              </p>
            ))}
          </div>
        </div>
      )}

      {warnings.length > 0 && (
        <div className='space-y-1.5'>
          <span className={`${SVR_TAG_BASE} bg-[#EF6C00]`}>
            {L('Important Notes', 'ملاحظات مهمة')}
          </span>
          <div className='space-y-1 text-sm text-foreground/90'>
            {warnings.map((w, idx) => (
              <p key={idx} dir='auto'>
                {idx + 1}. {w}
              </p>
            ))}
          </div>
        </div>
      )}

      {citations.length > 0 && (
        <div className='flex flex-wrap items-center gap-1.5 pt-1'>
          <BookOpen className='size-3.5 text-muted-foreground' />
          {citations.slice(0, 4).map((c, idx) => {
            const simPct =
              typeof c.similarity === 'number' ? ` (${Math.round(c.similarity * 100)}%)` : ''
            const label = c.label
              ? `${c.label.slice(0, 34)}${c.label.length > 34 ? '...' : ''}${simPct}`
              : c.source_ticket_id
                ? `#${c.source_ticket_id.slice(0, 4).toUpperCase()}${simPct}`
                : `Ref ${idx + 1}`
            return c.source_ticket_id ? (
              <Link
                key={idx}
                to='/tickets/$id'
                params={{ id: c.source_ticket_id }}
                className={`${SVR_TAG_BASE} bg-[#37474F] hover:opacity-90`}
              >
                {label}
              </Link>
            ) : (
              <span key={idx} className={`${SVR_TAG_BASE} bg-[#616161]`}>
                {label}
              </span>
            )
          })}
        </div>
      )}
    </div>
  )
}
