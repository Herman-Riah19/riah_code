import type React from 'react'
import { Box } from '@/components/atoms/Box'
import { Text } from '@/components/atoms/Text'

interface FieldLayoutProps {
  label: string
  id: string
  control: React.ReactNode
  helperText?: string
  error?: string
  containerClassName?: string
}

export function fieldLayout({
  label,
  id,
  control,
  helperText,
  error,
  containerClassName,
}: FieldLayoutProps): React.ReactElement {
  const message = error || helperText
  const messageId = message ? `${id}-description` : undefined

  return (
    <Box className={containerClassName}>
      <Text
        as="label"
        size="sm"
        weight="semibold"
        color="default"
        className="mb-1 block"
        htmlFor={id}
      >
        {label}
      </Text>
      {control}
      {message && (
        <Text
          id={messageId}
          size="xs"
          color={error ? 'error' : 'muted'}
          className="mt-1 block"
        >
          {message}
        </Text>
      )}
    </Box>
  )
}
