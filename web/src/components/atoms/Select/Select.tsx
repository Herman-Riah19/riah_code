import type React from 'react'

export interface SelectOption {
  value: string
  label: string
  disabled?: boolean
}

export interface SelectProps extends Omit<React.SelectHTMLAttributes<HTMLSelectElement>, 'children'> {
  variant?: 'default' | 'error' | 'success'
  options?: SelectOption[]
  className?: string
}

const VARIANT_MAP = {
  default: 'border-input',
  error: 'border-destructive',
  success: 'border-green-500',
} as const

export const Select: React.FC<SelectProps> = ({
  variant = 'default',
  options = [],
  className,
  ...rest
}) => {
  return (
    <select
      className={[
        'flex h-10 w-full rounded-md border bg-background px-3 py-2 text-sm ring-offset-background file:border-0 file:px-0 file:text-sm file:font-medium placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50',
        VARIANT_MAP[variant],
        className,
      ]
        .filter(Boolean)
        .join(' ')}
      {...rest}
    >
      {options.map((option) => (
        <option key={option.value} value={option.value} disabled={option.disabled}>
          {option.label}
        </option>
      ))}
    </select>
  )
}
