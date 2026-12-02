import type React from 'react'
import { Box } from '@/components/atoms/Box'
import { Button } from '@/components/atoms/Button'
import { Text } from '@/components/atoms/Text'
import type { ChatSessionSummary } from '../types/chat'

export interface SessionSidebarProps {
  sessions: ChatSessionSummary[]
  currentSessionId?: string
  onSelect: (sessionId: string) => void
  onCreate: () => void
  onDelete: (sessionId: string) => void
}

export const SessionSidebar: React.FC<SessionSidebarProps> = ({
  sessions,
  currentSessionId,
  onSelect,
  onCreate,
  onDelete,
}) => (
  <Box as="aside" className="w-72 shrink-0 border-r border-border p-4" aria-label="Sessions de chat">
    <Button isFullWidth onClick={onCreate} aria-label="Nouvelle conversation">
      Nouvelle conversation
    </Button>
    <Box className="mt-4 space-y-2">
      {sessions.map((chatSession) => (
        <Box
          key={chatSession.id}
          className={[
            'rounded-lg border p-3',
            chatSession.id === currentSessionId ? 'border-primary bg-accent' : 'border-border',
          ].join(' ')}
        >
          <Box
            as="button"
            className="w-full text-left"
            onClick={() => onSelect(chatSession.id)}
            aria-label={`Ouvrir ${chatSession.title}`}
          >
            <Text size="sm" weight="semibold" className="truncate">{chatSession.title}</Text>
            <Text size="xs" color="muted">{chatSession.messageCount} messages</Text>
          </Box>
          <Button
            variant="ghost"
            size="xs"
            className="mt-2"
            onClick={() => onDelete(chatSession.id)}
            aria-label={`Supprimer ${chatSession.title}`}
          >
            Supprimer
          </Button>
        </Box>
      ))}
      {sessions.length === 0 && (
        <Text size="sm" color="muted">Aucune conversation</Text>
      )}
    </Box>
  </Box>
)
