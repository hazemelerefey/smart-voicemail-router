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
 * Official Sada AI assistant avatar from docs/product/avatars.
 * Renders the animated SVG in main/sidebar/hero slots and the static SVG at compact badge sizes.
 */
export function AgentPersonaAvatar({
  role,
  size = 32,
  animated,
  className,
}: {
  role?: string | null
  size?: number
  animated?: boolean
  className?: string
}) {
  const useAnimated = animated ?? size >= 28
  const roleLabel =
    role === 'admin'
      ? 'Sada · Exec Analyst'
      : role === 'supervisor'
        ? 'Sada · Team Lead AI'
        : 'Sada · Care Colleague'

  return (
    <span
      className={cn(
        'inline-flex shrink-0 items-center justify-center overflow-hidden rounded-xl',
        className
      )}
      style={{ width: size, height: size }}
    >
      <img
        src={useAnimated ? '/brand/sada-avatar-animated.svg' : '/brand/sada-avatar.svg'}
        alt={roleLabel}
        width={size}
        height={size}
        draggable={false}
        className='size-full select-none object-contain'
      />
    </span>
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
