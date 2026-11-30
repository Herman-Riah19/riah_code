import { useId } from 'react'
import { Input, type InputProps } from '@/components/atoms/Input'
import { fieldLayout } from '../fieldLayout'

export interface TextFieldProps extends Omit<InputProps, 'variant'> {
  label: string
  helperText?: string
  error?: string
  containerClassName?: string
  variant?: 'default' | 'error' | 'success'
}

export function TextField({
  label,
  helperText,
  error,
  containerClassName,
  id: idProp,
  className,
  variant = 'default',
  ...inputProps
}: TextFieldProps) {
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
      <Input
        {...inputProps}
        id={id}
        className={className}
        variant={hasError ? 'error' : variant}
        aria-invalid={hasError || inputProps['aria-invalid'] || undefined}
        aria-describedby={messageId ?? inputProps['aria-describedby']}
      />
    ),
  })
}

TextField.displayName = 'TextField'
