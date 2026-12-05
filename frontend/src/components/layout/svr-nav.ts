import {
  Activity,
  AlertTriangle,
  Bot,
  Building2,
  CheckCircle2,
  Clock,
  CreditCard,
  Gauge,
  History,
  Inbox,
  LayoutDashboard,
  PhoneCall,
  Settings,
  Smartphone,
  Users,
} from 'lucide-react'
import { type Locale, UI_COPY } from '@/lib/i18n'
import type { UserRole } from '@/lib/types'
import type { NavGroup } from './types'

export function buildSvrNavGroups(
  role: UserRole,
  locale: Locale,
  reviewBadgeCount?: number
): NavGroup[] {
  const t = UI_COPY[locale]

  if (role === 'admin') {
    return [
      {
        title: t.navSectionOps,
        items: [
          {
            title: locale === 'ar' ? 'نظرة عامة' : 'Overview',
            url: '/overview',
            icon: LayoutDashboard,
          },
          {
            title: t.navAssistant,
            url: '/assistant',
            icon: Bot,
          },
          {
            title: locale === 'ar' ? 'أداء النظام' : 'System Performance',
            url: '/system-performance',
            icon: Gauge,
          },
        ],
      },
      {
        title: locale === 'ar' ? 'الأقسام والمشرفون' : 'Departments',
        items: [
          {
            title: locale === 'ar' ? 'كل الأقسام' : 'All Departments',
            url: '/departments',
            icon: Building2,
          },
          {
            title: locale === 'ar' ? 'الشبكة والشرائح' : 'Network & SIM',
            url: '/departments/network',
            icon: Activity,
          },
          {
            title: locale === 'ar' ? 'الفواتير والعروض' : 'Billing & Offers',
            url: '/departments/billing',
            icon: CreditCard,
          },
          {
            title: locale === 'ar' ? 'التطبيق والحساب' : 'Digital App',
            url: '/departments/app',
            icon: Smartphone,
          },
          {
            title: locale === 'ar' ? 'خدمة العملاء' : 'Customer Care',
            url: '/departments/care',
            icon: Users,
          },
        ],
      },
      {
        title: t.navSectionAdmin,
        items: [
          {
            title: t.navAgents,
            url: '/admin/agents',
            icon: Users,
          },
          {
            title: t.navAuditLog,
            url: '/audit-log',
            icon: History,
          },
          {
            title: t.navSettings,
            url: '/admin/settings',
            icon: Settings,
          },
        ],
      },
    ]
  }

  if (role === 'supervisor') {
    return [
      {
        title: locale === 'ar' ? 'إدارة القسم' : 'Department',
        items: [
          {
            title: locale === 'ar' ? 'نظرة عامة' : 'Overview',
            url: '/overview',
            icon: LayoutDashboard,
          },
          {
            title: locale === 'ar' ? 'فريق العمل' : 'My Team',
            url: '/departments',
            icon: Building2,
          },
          {
            title: t.navQueue,
            url: '/dashboard',
            icon: Inbox,
          },
          {
            title: t.navReviewQueue,
            url: '/review-queue',
            icon: AlertTriangle,
            badge:
              typeof reviewBadgeCount === 'number' && reviewBadgeCount > 0
                ? String(reviewBadgeCount)
                : undefined,
          },
          {
            title: t.navResolvedCases,
            url: '/resolved',
            icon: CheckCircle2,
          },
          {
            title: t.navFollowUpQueue,
            url: '/follow-up',
            icon: Clock,
          },
          {
            title: t.navAssistant,
            url: '/assistant',
            icon: Bot,
          },
        ],
      },
    ]
  }

  // Specialist employee daily workspace
  return [
    {
      title: locale === 'ar' ? 'مهامي اليومية' : 'My Work',
      items: [
        {
          title: t.navMyTickets,
          url: '/my-tickets',
          icon: PhoneCall,
        },
        {
          title: t.navAssistant,
          url: '/assistant',
          icon: Bot,
        },
        {
          title: t.navResolvedCases,
          url: '/resolved',
          icon: CheckCircle2,
        },
        {
          title: t.navFollowUpQueue,
          url: '/follow-up',
          icon: Clock,
        },
      ],
    },
  ]
}

export { Activity }
