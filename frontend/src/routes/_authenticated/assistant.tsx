import { createFileRoute } from '@tanstack/react-router'
import { AssistantWorkspacePage } from '@/features/assistant'

export type AssistantView =
  | 'chat'
  | 'routines'
  | 'skills'
  | 'tools'
  | 'memory'
  | 'library'

type AssistantSearch = {
  session?: string
  view?: AssistantView
  tab?: 'sessions' | 'knowledge'
}

const VALID_VIEWS = new Set<AssistantView>([
  'chat',
  'routines',
  'skills',
  'tools',
  'memory',
  'library',
])

export const Route = createFileRoute('/_authenticated/assistant')({
  validateSearch: (search: Record<string, unknown>): AssistantSearch => {
    const rawView = typeof search.view === 'string' ? (search.view as AssistantView) : undefined
    const rawTab =
      search.tab === 'knowledge' || search.tab === 'sessions' ? search.tab : undefined
    return {
      session: typeof search.session === 'string' ? search.session : undefined,
      view:
        rawView && VALID_VIEWS.has(rawView)
          ? rawView
          : rawTab === 'knowledge'
            ? 'skills'
            : undefined,
      tab: rawTab,
    }
  },
  component: AssistantWorkspacePage,
})
