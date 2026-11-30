import type React from 'react'
import { cn } from '@/lib/cn'

export interface CardTitleProps extends React.HTMLAttributes<HTMLDivElement> {
  className?: string
  children?: React.ReactNode
}

export const CardTitle: React.FC<CardTitleProps> = ({ className, children, ...props }) => {
  return (
    <div
      data-slot="card-title"
      className={cn('text-base leading-snug font-medium', className)}
      {...props}
    >
      {children}
    </div>
  )
}

CardTitle.displayName = 'CardTitle'
