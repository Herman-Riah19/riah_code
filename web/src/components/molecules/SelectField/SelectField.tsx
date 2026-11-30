import { useId } from 'react'
import { Select, type SelectOption, type SelectProps } from '@/components/atoms/Select'
import { fieldLayout } from '../fieldLayout'

export interface SelectFieldProps extends Omit<SelectProps, 'variant'> {
  label: string
  options: SelectOption[]
  helperText?: string
  error?: string
  containerClassName?: string
}

export function SelectField({
  label,
  helperText,
  error,
  containerClassName,
  id: idProp,
  className,
  ...selectProps
}: SelectFieldProps) {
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
      <Select
        {...selectProps}
        id={id}
        className={className}
        variant={hasError ? 'error' : 'default'}
        aria-invalid={hasError || selectProps['aria-invalid'] || undefined}
        aria-describedby={messageId ?? selectProps['aria-describedby']}
      />
    ),
  })
}

SelectField.displayName = 'SelectField'
