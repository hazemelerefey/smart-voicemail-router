import { Languages } from 'lucide-react'
import { useSvr } from '@/context/svr-provider'
import { Button } from '@/components/ui/button'
import { Header } from '@/components/layout/header'
import { ProfileDropdown } from '@/components/profile-dropdown'
import { Search } from '@/components/search'
import { AssistantNotificationsPopover } from '@/components/svr/assistant-notifications-popover'
import { QueueStreamStatus } from '@/components/svr/queue-stream-status'
import { ThemeSwitch } from '@/components/theme-switch'

export function SvrHeader() {
  const { locale, setLocale } = useSvr()

  return (
    <Header fixed className='pe-3 sm:pe-4'>
      <div className='min-w-0 flex-1'>
        <Search placeholder={locale === 'ar' ? 'بحث...' : 'Search'} />
      </div>
      <div className='ms-auto flex shrink-0 items-center gap-1.5 sm:gap-2'>
        <div className='hidden sm:flex items-center'>
          <QueueStreamStatus />
        </div>
        <AssistantNotificationsPopover />

        <Button
          variant='ghost'
          size='sm'
          onClick={() => setLocale(locale === 'en' ? 'ar' : 'en')}
          aria-label={locale === 'en' ? 'Switch to Arabic' : 'Switch to English'}
        >
          <Languages className='size-4' />
          <span className='hidden sm:inline'>{locale === 'en' ? 'العربية' : 'EN'}</span>
        </Button>

        <ThemeSwitch />
        <ProfileDropdown />
      </div>
    </Header>
  )
}
