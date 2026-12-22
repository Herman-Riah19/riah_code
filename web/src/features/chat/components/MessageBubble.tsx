import type React from 'react'
import { Box } from '@/components/atoms/Box'
import { Text } from '@/components/atoms/Text'
import type { ChatMessage } from '../types/chat'

export interface MessageBubbleProps {
  message: ChatMessage
  isStreaming?: boolean
}

export const MessageBubble: React.FC<MessageBubbleProps> = ({
  message,
  isStreaming = false,
}) => {
  const isUser = message.role === 'user'
  const content = isStreaming
    ? message.content.length > 0
      ? `${message.content}▍`
      : '▍'
    : message.content
  return (
    <Box className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}>
      <Box
        className={[
          'max-w-[75%] rounded-xl px-4 py-3',
          isUser ? 'bg-primary text-primary-foreground' : 'border border-border bg-card',
        ].join(' ')}
      >
        <Text size="sm" weight="semibold" color={isUser ? 'accent' : 'muted'} className="mb-1">
          {isUser ? 'Vous' : message.role === 'assistant' ? 'Assistant' : 'Systeme'}
        </Text>
        <Text
          size="md"
          color={isUser ? 'default' : 'default'}
          className="whitespace-pre-wrap"
        >
          {content}
        </Text>
      </Box>
    </Box>
  )
}
