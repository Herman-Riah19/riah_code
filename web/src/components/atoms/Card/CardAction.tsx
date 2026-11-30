import type React from 'react'
import { cn } from '@/lib/cn'

export interface CardActionProps extends React.HTMLAttributes<HTMLDivElement> {
  className?: string
  children?: React.ReactNode
}

export const CardAction: React.FC<CardActionProps> = ({ className, children, ...props }) => {
  return (
    <div
      data-slot="card-action"
      className={cn('col-start-2 row-span-2 row-start-1 self-start justify-self-end', className)}
      {...props}
    >
      {children}
    </div>
  )
}

CardAction.displayName = 'CardAction'
