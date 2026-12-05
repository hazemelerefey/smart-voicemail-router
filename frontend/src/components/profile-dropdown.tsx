import { Link, useNavigate } from '@tanstack/react-router'
import { FileText, LifeBuoy, LogOut, ShieldCheck, User } from 'lucide-react'
import { useSvr } from '@/context/svr-provider'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { OperatorProfileAvatar } from '@/components/svr/svr-avatars'
import { UI_COPY } from '@/lib/i18n'

export function ProfileDropdown() {
  const { user, logout, locale } = useSvr()
  const navigate = useNavigate()
  const t = UI_COPY[locale]

  if (!user) return null

  const handleSignOut = async () => {
    await logout()
    void navigate({ to: '/login', replace: true })
  }

  return (
    <DropdownMenu modal={false}>
      <DropdownMenuTrigger asChild>
        <Button variant='ghost' className='relative h-8 w-8 rounded-full p-0' aria-label={user.full_name}>
          <OperatorProfileAvatar name={user.full_name} role={user.role} size={32} rounded='full' />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent className='w-56' align='end' forceMount>
        <DropdownMenuLabel className='font-normal'>
          <div className='flex flex-col gap-1.5'>
            <p className='text-sm leading-snug font-medium'>{user.full_name}</p>
            <p className='text-xs leading-snug text-muted-foreground'>
              {user.role} · {user.email}
            </p>
          </div>
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuGroup>
          <DropdownMenuItem asChild>
            <Link to='/account'>
              <User className='me-2 size-4' />
              {locale === 'ar' ? 'الحساب والملف الشخصي' : 'Account & Profile'}
            </Link>
          </DropdownMenuItem>
          <DropdownMenuItem asChild>
            <Link to='/support'>
              <LifeBuoy className='me-2 size-4' />
              {locale === 'ar' ? 'الدعم ودليل التشغيل' : 'Support'}
            </Link>
          </DropdownMenuItem>
          <DropdownMenuItem asChild>
            <Link to='/privacy'>
              <ShieldCheck className='me-2 size-4' />
              {t.privacy}
            </Link>
          </DropdownMenuItem>
          <DropdownMenuItem asChild>
            <Link to='/terms'>
              <FileText className='me-2 size-4' />
              {t.terms}
            </Link>
          </DropdownMenuItem>
        </DropdownMenuGroup>
        <DropdownMenuSeparator />
        <DropdownMenuItem variant='destructive' onClick={() => void handleSignOut()}>
          <LogOut className='me-2 size-4' />
          {t.signOut}
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
