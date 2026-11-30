import type React from 'react'
import { cn } from '@/lib/cn'

export interface CardContentProps extends React.HTMLAttributes<HTMLDivElement> {
  className?: string
  children?: React.ReactNode
}

export const CardContent: React.FC<CardContentProps> = ({ className, children, ...props }) => {
  return (
    <div
      data-slot="card-content"
      className={cn('px-(--card-spacing)', className)}
      {...props}
    >
      {children}
    </div>
  )
}

CardContent.displayName = 'CardContent'
