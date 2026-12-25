export interface AiQuickPrompt {
  key: 'stats' | 'tickets' | 'notices' | 'help'
  labelKey: string
  promptKey: string
  permission?: string
}

export const AI_QUICK_PROMPTS: AiQuickPrompt[] = [
  {
    key: 'stats',
    labelKey: 'aiEntry.prompts.stats.label',
    promptKey: 'aiEntry.prompts.stats.prompt',
    permission: 'module_monitor:online:query',
  },
  {
    key: 'tickets',
    labelKey: 'aiEntry.prompts.tickets.label',
    promptKey: 'aiEntry.prompts.tickets.prompt',
    permission: 'module_system:ticket:query',
  },
  {
    key: 'notices',
    labelKey: 'aiEntry.prompts.notices.label',
    promptKey: 'aiEntry.prompts.notices.prompt',
    permission: 'module_system:notice:query',
  },
  {
    key: 'help',
    labelKey: 'aiEntry.prompts.help.label',
    promptKey: 'aiEntry.prompts.help.prompt',
  },
]

const AI_CHAT_PATH = '/subPages/module_ai/chat/index'

export function buildAiChatUrl(options: { prompt?: string, sessionId?: string | number, showSessions?: boolean } = {}): string {
  const query: string[] = []
  if (options.sessionId)
    query.push(`session_id=${options.sessionId}`)
  else if (options.prompt?.trim())
    query.push(`prompt=${encodeURIComponent(options.prompt.trim())}`)
  if (options.showSessions)
    query.push('sessions=1')
  return query.length > 0 ? `${AI_CHAT_PATH}?${query.join('&')}` : AI_CHAT_PATH
}
