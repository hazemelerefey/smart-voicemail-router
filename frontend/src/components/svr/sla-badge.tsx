import { useEffect, useState } from 'react'
import { Clock } from 'lucide-react'
import type { Locale } from '@/lib/i18n'

const SLA_MINUTES: Record<string, number> = {
  urgent: 15,
  high: 30,
  normal: 60,
  low: 120,
}

const SLA_PILL_BASE =
  'svr-tag inline-flex w-fit shrink-0 items-center gap-1 whitespace-nowrap rounded-md border-0 px-2 py-0.5 text-[11px] font-semibold leading-4 tracking-tight shadow-sm tabular-nums'

function formatCountdownSeconds(diffSeconds: number, locale: Locale): string {
  const sign = diffSeconds < 0 ? '-' : ''
  const abs = Math.abs(Math.trunc(diffSeconds))
  if (abs < 3600) {
    const mins = Math.floor(abs / 60)
    const secs = abs % 60
    return `${sign}${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`
  }
  const hours = Math.floor(abs / 3600)
  const mins = Math.floor((abs % 3600) / 60)
  if (locale === 'ar') {
    return mins > 0 ? `${sign}${hours} س ${mins} د` : `${sign}${hours} س`
  }
  return mins > 0 ? `${sign}${hours}h ${mins}m` : `${sign}${hours}h`
}

function formatResponseMins(seconds: number | null | undefined, locale: Locale): string {
  if (seconds === null || seconds === undefined) return ''
  const mins = Math.max(0, Math.round(seconds / 60))
  return locale === 'ar' ? ` (${mins} د)` : ` (${mins}m)`
}

export function SlaCountdownBadge({
  createdAt,
  priority,
  status,
  locale,
  slaDueAt,
  slaTargetMinutes,
  slaState,
  firstCallbackAt,
  responseTimeSeconds,
  slaDelaySeconds,
  slaRemainingSeconds,
}: {
  createdAt: string
  priority: string | null | undefined
  status: string
  locale: Locale
  slaDueAt?: string | null
  slaTargetMinutes?: number | null
  slaState?: string | null
  firstCallbackAt?: string | null
  responseTimeSeconds?: number | null
  slaDelaySeconds?: number | null
  slaRemainingSeconds?: number | null
}) {
  const isFrozen = Boolean(firstCallbackAt) || status === 'resolved' || status === 'closed'
  const [nowMs, setNowMs] = useState(() => Date.now())

  useEffect(() => {
    if (isFrozen) return
    const id = window.setInterval(() => setNowMs(Date.now()), 1000)
    return () => window.clearInterval(id)
  }, [isFrozen])

  if (isFrozen) {
    const breached =
      slaState === 'breached' || (typeof slaDelaySeconds === 'number' && slaDelaySeconds > 0)
    if (breached) {
      const delaySec =
        typeof slaDelaySeconds === 'number' && slaDelaySeconds > 0
          ? -slaDelaySeconds
          : typeof slaRemainingSeconds === 'number' && slaRemainingSeconds < 0
            ? slaRemainingSeconds
            : -60
      return (
        <span className={`${SLA_PILL_BASE} bg-[#FF1744] text-white`}>
          <Clock className='size-3 shrink-0' />
          <bdi dir='ltr'>
            {locale === 'ar' ? 'متأخر' : 'Overdue'} {formatCountdownSeconds(delaySec, locale)}
          </bdi>
        </span>
      )
    }
    return (
      <span className={`${SLA_PILL_BASE} bg-[#00C853] text-white`}>
        <Clock className='size-3 shrink-0' />
        <span>
          {locale === 'ar' ? 'ضمن المهلة' : 'On time'}
          {formatResponseMins(responseTimeSeconds, locale)}
        </span>
      </span>
    )
  }

  let deadlineMs: number
  if (slaDueAt) {
    deadlineMs = Date.parse(slaDueAt)
  } else {
    const createdMs = Date.parse(createdAt)
    const targetMins = slaTargetMinutes ?? SLA_MINUTES[(priority ?? 'normal').toLowerCase()] ?? 60
    deadlineMs = createdMs + targetMins * 60_000
  }
  if (!Number.isFinite(deadlineMs)) {
    return null
  }

  const diffSec = Math.floor((deadlineMs - nowMs) / 1000)

  if (diffSec < 0) {
    return (
      <span className={`${SLA_PILL_BASE} bg-[#FF1744] text-white`}>
        <Clock className='size-3 shrink-0' />
        <bdi dir='ltr'>
          {locale === 'ar' ? 'تأخير' : 'Overdue'} {formatCountdownSeconds(diffSec, locale)}
        </bdi>
      </span>
    )
  }

  if (diffSec <= 300) {
    return (
      <span className={`${SLA_PILL_BASE} bg-[#EF6C00] text-white`}>
        <Clock className='size-3 shrink-0' />
        <bdi dir='ltr'>{formatCountdownSeconds(diffSec, locale)}</bdi>
      </span>
    )
  }

  return (
    <span className={`${SLA_PILL_BASE} bg-[#0288D1] text-white`}>
      <Clock className='size-3 shrink-0' />
      <bdi dir='ltr'>{formatCountdownSeconds(diffSec, locale)}</bdi>
    </span>
  )
}
