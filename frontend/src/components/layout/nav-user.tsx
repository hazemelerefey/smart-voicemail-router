import { Link, useNavigate } from '@tanstack/react-router'
import { ChevronsUpDown, FileText, LifeBuoy, LogOut, ShieldCheck, User } from 'lucide-react'
import { useSvr } from '@/context/svr-provider'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import {
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  useSidebar,
} from '@/components/ui/sidebar'
import { OperatorProfileAvatar } from '@/components/svr/svr-avatars'
import { UI_COPY } from '@/lib/i18n'

export function NavUser() {
  const { isMobile } = useSidebar()
  const { user, logout, locale } = useSvr()
  const navigate = useNavigate()
  const t = UI_COPY[locale]

  if (!user) return null

  const handleSignOut = async () => {
    await logout()
    void navigate({ to: '/login', replace: true })
  }

  return (
    <SidebarMenu>
      <SidebarMenuItem>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <SidebarMenuButton
              size='lg'
              className='data-[state=open]:bg-sidebar-accent data-[state=open]:text-sidebar-accent-foreground'
            >
              <OperatorProfileAvatar name={user.full_name} role={user.role} size={32} rounded='lg' />
              <div className='grid flex-1 text-start text-sm leading-tight'>
                <span className='truncate font-semibold'>{user.full_name}</span>
                <span className='truncate text-xs text-muted-foreground'>{user.email}</span>
              </div>
              <ChevronsUpDown className='ms-auto size-4' />
            </SidebarMenuButton>
          </DropdownMenuTrigger>
          <DropdownMenuContent
            className='w-(--radix-dropdown-menu-trigger-width) min-w-56 rounded-lg'
            side={isMobile ? 'bottom' : 'right'}
            align='end'
            sideOffset={4}
          >
            <DropdownMenuLabel className='p-0 font-normal'>
              <div className='flex items-center gap-2 px-1 py-1.5 text-start text-sm'>
                <OperatorProfileAvatar name={user.full_name} role={user.role} size={32} rounded='lg' />
                <div className='grid flex-1 text-start text-sm leading-tight'>
                  <span className='truncate font-semibold'>{user.full_name}</span>
                  <span className='truncate text-xs text-muted-foreground'>
                    {user.role.toUpperCase()} · {user.email}
                  </span>
                </div>
              </div>
            </DropdownMenuLabel>
            <DropdownMenuSeparator />
            <DropdownMenuGroup>
              <DropdownMenuItem asChild>
                <Link to='/account'>
                  <User />
                  {locale === 'ar' ? 'الحساب والملف الشخصي' : 'Account & Profile'}
                </Link>
              </DropdownMenuItem>
              <DropdownMenuItem asChild>
                <Link to='/support'>
                  <LifeBuoy />
                  {locale === 'ar' ? 'الدعم ودليل التشغيل' : 'Support'}
                </Link>
              </DropdownMenuItem>
              <DropdownMenuItem asChild>
                <Link to='/privacy'>
                  <ShieldCheck />
                  {t.privacy}
                </Link>
              </DropdownMenuItem>
              <DropdownMenuItem asChild>
                <Link to='/terms'>
                  <FileText />
                  {t.terms}
                </Link>
              </DropdownMenuItem>
            </DropdownMenuGroup>
            <DropdownMenuSeparator />
            <DropdownMenuItem variant='destructive' onClick={() => void handleSignOut()}>
              <LogOut />
              {t.signOut}
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </SidebarMenuItem>
    </SidebarMenu>
  )
}
