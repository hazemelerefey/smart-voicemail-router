import { useId } from 'react'
import { cn } from '@/lib/utils'

const ROUNDED_CLASS = {
  full: 'rounded-full',
  lg: 'rounded-lg',
  xl: 'rounded-xl',
} as const

function hashSeed(input: string): number {
  let h = 2166136261
  for (let i = 0; i < input.length; i += 1) {
    h ^= input.charCodeAt(i)
    h = Math.imul(h, 16777619)
  }
  return h >>> 0
}

const STUDIO_PALETTES = [
  { top: '#1E293B', bottom: '#0F172A', accent: '#38BDF8', collar: '#1E3A5F' },
  { top: '#01494F', bottom: '#072A2E', accent: '#01D6D0', collar: '#0E4B52' },
  { top: '#1E2438', bottom: '#111626', accent: '#60A5FA', collar: '#283250' },
  { top: '#27272A', bottom: '#141417', accent: '#2DD4BF', collar: '#32323A' },
  { top: '#18302B', bottom: '#0C1C19', accent: '#34D399', collar: '#22443D' },
  { top: '#2C2233', bottom: '#17111C', accent: '#A78BFA', collar: '#3B2D45' },
] as const

const SKIN_TONES = [
  { base: '#F1C7A8', shade: '#DDA884' },
  { base: '#E4AE88', shade: '#C98E66' },
  { base: '#C68B63', shade: '#A86E48' },
  { base: '#9B6544', shade: '#7E4D30' },
] as const

const HAIR_TONES = ['#18181B', '#27201C', '#3A2820', '#1F2937', '#2E2623'] as const

/**
 * Crisp studio-grade illustrated SVG avatar for SVR AI Assistant personas.
 * Tailored per role: Exec Analyst (admin), Team Lead AI (supervisor), Care Colleague (agent).
 */
export function AgentPersonaAvatar({
  role,
  size = 32,
  className,
}: {
  role?: string | null
  size?: number
  className?: string
}) {
  const uid = useId().replace(/:/g, '')
  const normalized = role === 'admin' ? 'admin' : role === 'supervisor' ? 'supervisor' : 'agent'

  const gradId = `agent-bg-${uid}`
  const visorId = `agent-visor-${uid}`
  const glowId = `agent-glow-${uid}`

  const backdrop =
    normalized === 'admin'
      ? { top: '#0B353B', bottom: '#06181C', ring: '#01D6D0', accent: '#38BDF8' }
      : normalized === 'supervisor'
        ? { top: '#122940', bottom: '#0A1624', ring: '#2979FF', accent: '#01D6D0' }
        : { top: '#0D3834', bottom: '#081D1B', ring: '#00BFA5', accent: '#01D6D0' }

  return (
    <svg
      width={size}
      height={size}
      viewBox='0 0 64 64'
      fill='none'
      xmlns='http://www.w3.org/2000/svg'
      aria-hidden='true'
      className={cn('shrink-0 overflow-hidden rounded-xl ring-1 ring-border/70', className)}
    >
      <defs>
        <linearGradient id={gradId} x1='8' y1='4' x2='56' y2='60' gradientUnits='userSpaceOnUse'>
          <stop offset='0%' stopColor={backdrop.top} />
          <stop offset='100%' stopColor={backdrop.bottom} />
        </linearGradient>
        <linearGradient id={visorId} x1='16' y1='20' x2='48' y2='36' gradientUnits='userSpaceOnUse'>
          <stop offset='0%' stopColor='#082026' />
          <stop offset='100%' stopColor='#103B44' />
        </linearGradient>
        <radialGradient id={glowId} cx='0.5' cy='0.35' r='0.55'>
          <stop offset='0%' stopColor={backdrop.ring} stopOpacity='0.28' />
          <stop offset='100%' stopColor={backdrop.ring} stopOpacity='0' />
        </radialGradient>
      </defs>

      <rect width='64' height='64' rx='14' fill={`url(#${gradId})`} />
      <rect width='64' height='64' rx='14' fill={`url(#${glowId})`} />

      {/* Subtle top specular rim */}
      <path d='M14 2.5H50' stroke='rgba(255,255,255,0.22)' strokeWidth='1.5' strokeLinecap='round' />

      {normalized === 'admin' && (
        <>
          {/* Telemetry precision arc */}
          <path
            d='M13 24C14 14 22 8 32 8C42 8 50 14 51 24'
            stroke={backdrop.ring}
            strokeOpacity='0.4'
            strokeWidth='1.6'
            strokeDasharray='3 3'
          />
          {/* Executive collar shoulders */}
          <path
            d='M12 61C13.5 49 21 44 32 44C43 44 50.5 49 52 61H12Z'
            fill='#132934'
            stroke='rgba(255,255,255,0.14)'
            strokeWidth='1.2'
          />
          <path d='M25 45L32 54L39 45' fill='#1B3D4B' />
          <path d='M32 48V59' stroke={backdrop.ring} strokeWidth='2' strokeLinecap='round' />
          {/* Owl-inspired analyst head */}
          <rect
            x='17'
            y='16'
            width='30'
            height='26'
            rx='12'
            fill='#E6F4F5'
            stroke='rgba(255,255,255,0.35)'
            strokeWidth='1.2'
          />
          {/* Ear crests */}
          <path d='M18 19L23 13L27 17' fill='#CFE9EC' />
          <path d='M46 19L41 13L37 17' fill='#CFE9EC' />
          {/* Precision optical visor */}
          <rect x='20' y='23' width='24' height='11' rx='5.5' fill={`url(#${visorId})`} />
          <circle cx='27' cy='28.5' r='3' fill={backdrop.ring} />
          <circle cx='37' cy='28.5' r='3' fill={backdrop.ring} />
          <circle cx='27.9' cy='27.5' r='1' fill='#FFFFFF' />
          <circle cx='37.9' cy='27.5' r='1' fill='#FFFFFF' />
          {/* Beak/sensor */}
          <path d='M30.2 35.2L32 37.8L33.8 35.2H30.2Z' fill={backdrop.accent} />
        </>
      )}

      {normalized === 'supervisor' && (
        <>
          {/* Team-lead shoulders with chevron pin */}
          <path
            d='M12 61C14 49 21.5 44 32 44C42.5 44 50 49 52 61H12Z'
            fill='#182E49'
            stroke='rgba(255,255,255,0.16)'
            strokeWidth='1.2'
          />
          <path d='M27 51L32 47L37 51' stroke={backdrop.accent} strokeWidth='2' strokeLinecap='round' strokeLinejoin='round' />
          <path d='M28.5 55L32 52L35.5 55' stroke={backdrop.accent} strokeOpacity='0.75' strokeWidth='1.8' strokeLinecap='round' strokeLinejoin='round' />
          {/* Headset band */}
          <path
            d='M16 30V27C16 17.5 23 11 32 11C41 11 48 17.5 48 27V30'
            stroke={backdrop.accent}
            strokeWidth='2.6'
            strokeLinecap='round'
          />
          <rect x='13' y='25' width='5' height='11' rx='2.5' fill={backdrop.accent} />
          <rect x='46' y='25' width='5' height='11' rx='2.5' fill={backdrop.accent} />
          {/* Assistant head */}
          <rect
            x='18'
            y='16'
            width='28'
            height='26'
            rx='12'
            fill='#EDF4FA'
            stroke='rgba(255,255,255,0.35)'
            strokeWidth='1.2'
          />
          {/* Visor */}
          <rect x='21' y='23' width='22' height='10' rx='5' fill={`url(#${visorId})`} />
          <rect x='24.5' y='26.5' width='5.2' height='3' rx='1.5' fill={backdrop.accent} />
          <rect x='34.3' y='26.5' width='5.2' height='3' rx='1.5' fill={backdrop.accent} />
          {/* Boom microphone */}
          <path d='M47 34C46 39 41 40 35 39.5' stroke='#94A3B8' strokeWidth='1.8' strokeLinecap='round' />
          <circle cx='34' cy='39.5' r='2' fill={backdrop.accent} />
        </>
      )}

      {normalized === 'agent' && (
        <>
          {/* Voice wave rings */}
          <path
            d='M11 26C9.5 28 9.5 32 11 34'
            stroke={backdrop.accent}
            strokeOpacity='0.65'
            strokeWidth='1.8'
            strokeLinecap='round'
          />
          <path
            d='M53 26C54.5 28 54.5 32 53 34'
            stroke={backdrop.accent}
            strokeOpacity='0.65'
            strokeWidth='1.8'
            strokeLinecap='round'
          />
          {/* Care attire */}
          <path
            d='M13 61C15 49 22 44 32 44C42 44 49 49 51 61H13Z'
            fill='#113E39'
            stroke='rgba(255,255,255,0.16)'
            strokeWidth='1.2'
          />
          <path d='M26 44.5L32 52L38 44.5' fill='#1B5C54' />
          {/* Headset */}
          <path
            d='M16.5 29V26.5C16.5 17.5 23.2 11.5 32 11.5C40.8 11.5 47.5 17.5 47.5 26.5V29'
            stroke={backdrop.accent}
            strokeWidth='2.4'
            strokeLinecap='round'
          />
          <rect x='14' y='25' width='4.5' height='10' rx='2.2' fill={backdrop.accent} />
          <rect x='45.5' y='25' width='4.5' height='10' rx='2.2' fill={backdrop.accent} />
          {/* Friendly care bot head */}
          <rect
            x='18.5'
            y='16.5'
            width='27'
            height='25.5'
            rx='12.5'
            fill='#ECFDF9'
            stroke='rgba(255,255,255,0.35)'
            strokeWidth='1.2'
          />
          <rect x='21.5' y='22.5' width='21' height='11' rx='5.5' fill={`url(#${visorId})`} />
          {/* Friendly curved eyes */}
          <path d='M25.5 28.5C26.3 27 28.1 27 28.9 28.5' stroke={backdrop.accent} strokeWidth='2.2' strokeLinecap='round' />
          <path d='M35.1 28.5C35.9 27 37.7 27 38.5 28.5' stroke={backdrop.accent} strokeWidth='2.2' strokeLinecap='round' />
          {/* Smile */}
          <path d='M29 36.5C30.8 38 33.2 38 35 36.5' stroke='#0F4C46' strokeWidth='1.8' strokeLinecap='round' />
          {/* Mic boom */}
          <path d='M16.5 33.5C18 39 23 39.5 27.5 38.5' stroke='#94A3B8' strokeWidth='1.7' strokeLinecap='round' />
          <circle cx='28' cy='38.5' r='1.7' fill={backdrop.accent} />
        </>
      )}
    </svg>
  )
}

/**
 * Deterministic editorial SVG portrait avatar for telecom operators, supervisors, and specialists.
 */
export function OperatorProfileAvatar({
  name,
  role,
  size = 32,
  rounded = 'full',
  className,
}: {
  name: string
  role?: string | null
  size?: number
  rounded?: keyof typeof ROUNDED_CLASS
  className?: string
}) {
  const uid = useId().replace(/:/g, '')
  const seed = hashSeed(`${name || 'Operator'}:${role || 'agent'}`)

  const palette = STUDIO_PALETTES[seed % STUDIO_PALETTES.length] ?? STUDIO_PALETTES[0]
  const skin = SKIN_TONES[(seed >>> 3) % SKIN_TONES.length] ?? SKIN_TONES[0]
  const hairColor = HAIR_TONES[(seed >>> 5) % HAIR_TONES.length] ?? HAIR_TONES[0]
  const hairVariant = (seed >>> 8) % 5
  const hasGlasses = ((seed >>> 11) % 3) === 0 && role !== 'agent'

  const gradId = `op-bg-${uid}`
  const clipId = `op-clip-${uid}`
  const isAdmin = role === 'admin'
  const isSupervisor = role === 'supervisor'

  return (
    <svg
      width={size}
      height={size}
      viewBox='0 0 64 64'
      fill='none'
      xmlns='http://www.w3.org/2000/svg'
      role='img'
      aria-label={name || 'Operator avatar'}
      className={cn(
        'shrink-0 overflow-hidden ring-1 ring-border/75',
        ROUNDED_CLASS[rounded],
        className
      )}
    >
      <defs>
        <linearGradient id={gradId} x1='10' y1='6' x2='54' y2='60' gradientUnits='userSpaceOnUse'>
          <stop offset='0%' stopColor={palette.top} />
          <stop offset='100%' stopColor={palette.bottom} />
        </linearGradient>
        <clipPath id={clipId}>
          <rect width='64' height='64' rx={rounded === 'full' ? '32' : '14'} />
        </clipPath>
      </defs>

      <g clipPath={`url(#${clipId})`}>
        <rect width='64' height='64' fill={`url(#${gradId})`} />
        <circle cx='50' cy='14' r='18' fill={palette.accent} fillOpacity='0.12' />

        {/* Shoulders and attire */}
        <path
          d='M10 64C12.5 49.5 20.5 44 32 44C43.5 44 51.5 49.5 54 64H10Z'
          fill={palette.collar}
        />

        {isAdmin ? (
          <>
            <path d='M25 44.5L32 55L39 44.5H25Z' fill='#F1F5F9' />
            <path d='M30.5 47.5L32 55L33.5 47.5L32 45.5L30.5 47.5Z' fill={palette.accent} />
          </>
        ) : isSupervisor ? (
          <>
            <path d='M25 44.5L32 52L39 44.5' stroke='rgba(255,255,255,0.65)' strokeWidth='1.8' strokeLinecap='round' strokeLinejoin='round' />
            <circle cx='40' cy='52.5' r='2' fill={palette.accent} />
          </>
        ) : (
          <path d='M25 44.5C27.5 48.5 36.5 48.5 39 44.5' stroke='rgba(255,255,255,0.5)' strokeWidth='2' strokeLinecap='round' />
        )}

        {/* Neck */}
        <rect x='27.5' y='37' width='9' height='9' rx='4' fill={skin.shade} />

        {/* Ears */}
        <circle cx='20.5' cy='29' r='3.1' fill={skin.shade} />
        <circle cx='43.5' cy='29' r='3.1' fill={skin.shade} />

        {/* Specialist headset */}
        {!isAdmin && !isSupervisor && (
          <>
            <path
              d='M19.5 29V26.5C19.5 18.8 25 13 32 13C39 13 44.5 18.8 44.5 26.5V29'
              stroke='#CBD5E1'
              strokeWidth='2.2'
              strokeLinecap='round'
            />
            <rect x='17.5' y='25.5' width='3.6' height='7.5' rx='1.8' fill={palette.accent} />
            <rect x='42.9' y='25.5' width='3.6' height='7.5' rx='1.8' fill={palette.accent} />
          </>
        )}

        {/* Face */}
        <rect x='21' y='16.5' width='22' height='24' rx='11' fill={skin.base} />

        {/* Hair styles */}
        {hairVariant === 0 && (
          <path
            d='M20.5 25C20.5 16.5 25.5 12.5 32.5 12.5C39.5 12.5 43.5 16.8 43.5 25C41 20.5 37 19.5 32 19.5C27 19.5 23 20.5 20.5 25Z'
            fill={hairColor}
          />
        )}
        {hairVariant === 1 && (
          <path
            d='M20.5 25.5C19.5 16.5 26 11.5 33 12C39.5 12.5 44 17 43.5 25.5C40.5 21.5 35 18.5 29 19.5C24.5 20.2 22.5 22.5 20.5 25.5Z'
            fill={hairColor}
          />
        )}
        {hairVariant === 2 && (
          <path
            d='M20 26C20 15.5 25.5 12 32 12C38.5 12 44 15.5 44 26C42 20.5 38 18.5 32 18.5C26 18.5 22 20.5 20 26Z'
            fill={hairColor}
          />
        )}
        {hairVariant === 3 && (
          <>
            <path
              d='M20.5 24.5C20.5 16 25.5 12.5 32 12.5C38.5 12.5 43.5 16 43.5 24.5C41 21 37 20 32 20C27 20 23 21 20.5 24.5Z'
              fill={hairColor}
            />
            <circle cx='32' cy='11.8' r='4.2' fill={hairColor} />
          </>
        )}
        {hairVariant === 4 && (
          <path
            d='M20.5 24C21 17 25.5 13 32 13C38.5 13 43 17 43.5 24C40.5 20.5 36.5 20 32 20C27.5 20 23.5 20.5 20.5 24Z'
            fill={hairColor}
          />
        )}

        {/* Brows & eyes */}
        <path d='M24.8 25.2H28.8' stroke={hairColor} strokeWidth='1.3' strokeLinecap='round' />
        <path d='M35.2 25.2H39.2' stroke={hairColor} strokeWidth='1.3' strokeLinecap='round' />
        <circle cx='26.8' cy='28.2' r='1.45' fill='#111827' />
        <circle cx='37.2' cy='28.2' r='1.45' fill='#111827' />

        {hasGlasses && (
          <>
            <rect x='23.6' y='25.8' width='6.4' height='4.8' rx='1.5' stroke='#E2E8F0' strokeWidth='1.1' />
            <rect x='34' y='25.8' width='6.4' height='4.8' rx='1.5' stroke='#E2E8F0' strokeWidth='1.1' />
            <path d='M30 28H34' stroke='#E2E8F0' strokeWidth='1.1' />
          </>
        )}

        {/* Nose & composed smile */}
        <path d='M32 29.5V32.2' stroke={skin.shade} strokeWidth='1.2' strokeLinecap='round' />
        <path
          d='M29.2 35C30.8 36.4 33.2 36.4 34.8 35'
          stroke='#7C4A32'
          strokeWidth='1.4'
          strokeLinecap='round'
        />

        {/* Mic boom for care specialists */}
        {!isAdmin && !isSupervisor && (
          <>
            <path d='M19 32.5C21 37 25 38 28.5 37.5' stroke='#94A3B8' strokeWidth='1.4' strokeLinecap='round' />
            <circle cx='29' cy='37.5' r='1.4' fill={palette.accent} />
          </>
        )}
      </g>
    </svg>
  )
}
