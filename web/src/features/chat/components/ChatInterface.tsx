import type React from 'react'
import { Box } from '@/components/atoms/Box'
import { Heading } from '@/components/atoms/Heading'
import { Text } from '@/components/atoms/Text'
import { useChatSession } from '../hooks/useChatSession'
import { ChatInput } from './ChatInput'
import { MessageBubble } from './MessageBubble'
import { ModelSelector } from './ModelSelector'
import { SessionSidebar } from './SessionSidebar'

export const ChatInterface: React.FC = () => {
  const {
    session,
    sessions,
    isLoading,
    error,
    selectSession,
    createSession,
    deleteSession,
    sendMessage,
  } = useChatSession()

  return (
    <Box className="flex h-[calc(100vh-10rem)] overflow-hidden rounded-xl border border-border">
      <SessionSidebar
        sessions={sessions}
        currentSessionId={session?.id}
        onSelect={(sessionId) => void selectSession(sessionId)}
        onCreate={() => void createSession()}
        onDelete={(sessionId) => void deleteSession(sessionId)}
      />
      <Box className="flex min-w-0 flex-1 flex-col">
        <Box className="flex items-center justify-between border-b border-border px-4 py-3">
          <Heading level={2} size="lg" weight="semibold">
            {session?.title ?? 'Nouvelle conversation'}
          </Heading>
          <Box className="w-48">
            <ModelSelector
              models={[]}
              onChange={() => {}}
            />
          </Box>
        </Box>
        <Box className="flex-1 space-y-4 overflow-y-auto p-4">
          {!session && (
            <Text size="sm" color="muted">Creer une conversation pour commencer.</Text>
          )}
          {session?.messages.map((message) => (
            <MessageBubble key={message.id} message={message} />
          ))}
          {error && <Text size="sm" color="error">{error}</Text>}
        </Box>
        <Box className="border-t border-border p-4">
          <ChatInput
            disabled={false}
            isLoading={isLoading}
            onSend={sendMessage}
          />
        </Box>
      </Box>
    </Box>
  )
}
