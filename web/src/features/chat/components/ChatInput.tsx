import type React from 'react'
import { useState } from 'react'
import { Box } from '@/components/atoms/Box'
import { Button } from '@/components/atoms/Button'
import { Textarea } from '@/components/atoms/Textarea'

export interface ChatInputProps {
  onSend: (content: string) => Promise<void>
  disabled?: boolean
  isLoading?: boolean
}

export const ChatInput: React.FC<ChatInputProps> = ({
  onSend,
  disabled = false,
  isLoading = false,
}) => {
  const [content, setContent] = useState('')

  const handleSubmit = async () => {
    const trimmed = content.trim()
    if (!trimmed || disabled || isLoading) return
    try {
      await onSend(trimmed)
      setContent('')
    } catch {
      // Keep the draft available for retry; the parent displays the error.
    }
  }

  return (
    <Box className="flex items-end gap-3">
      <Textarea
        isFullWidth
        minRows={2}
        resize="none"
        value={content}
        disabled={disabled}
        onChange={(event) => setContent(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === 'Enter' && !event.shiftKey) {
            event.preventDefault()
            void handleSubmit()
          }
        }}
        aria-label="Message"
        placeholder="Posez une question..."
      />
      <Button
        onClick={handleSubmit}
        disabled={disabled || isLoading || content.trim().length === 0}
        isLoading={isLoading}
        aria-label="Envoyer"
      >
        Envoyer
      </Button>
    </Box>
  )
}
