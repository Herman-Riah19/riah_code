import { useId } from 'react'
import { Textarea, type TextareaProps } from '@/components/atoms/Textarea'
import { fieldLayout } from '../fieldLayout'

export interface TextareaFieldProps extends Omit<TextareaProps, 'variant'> {
  label: string
  helperText?: string
  error?: string
  containerClassName?: string
}

export function TextareaField({
  label,
  helperText,
  error,
  containerClassName,
  id: idProp,
  className,
  ...textareaProps
}: TextareaFieldProps) {
  const generatedId = useId()
  const id = idProp ?? generatedId
  const hasError = Boolean(error)
  const messageId = error || helperText ? `${id}-description` : undefined

  return fieldLayout({
    label,
    id,
    helperText,
    error,
    containerClassName,
    control: (
      <Textarea
        {...textareaProps}
        id={id}
        className={className}
        variant={hasError ? 'error' : 'default'}
        aria-invalid={hasError || textareaProps['aria-invalid'] || undefined}
        aria-describedby={messageId ?? textareaProps['aria-describedby']}
      />
    ),
  })
}

TextareaField.displayName = 'TextareaField'
