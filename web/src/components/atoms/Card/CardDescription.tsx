import type React from 'react'
import { cn } from '@/lib/cn'

export interface CardDescriptionProps extends React.HTMLAttributes<HTMLDivElement> {
  className?: string
  children?: React.ReactNode
}

export const CardDescription: React.FC<CardDescriptionProps> = ({
  className,
  children,
  ...props
}) => {
  return (
    <div
      data-slot="card-description"
      className={cn('text-sm text-muted-foreground', className)}
      {...props}
    >
      {children}
    </div>
  )
}

CardDescription.displayName = 'CardDescription'
