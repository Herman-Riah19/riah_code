import type React from 'react'
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from '@/components/atoms/Card'

export interface ContentCardProps extends React.HTMLAttributes<HTMLDivElement> {
  /** Titre de la carte */
  title?: string
  /** Sous-titre / description */
  description?: string
  /** Contenu principal (enfants) */
  children?: React.ReactNode
  /** Élément d'action affiché à droite du header */
  action?: React.ReactNode
  /** Pied de carte */
  footer?: React.ReactNode
  /** Taille de la carte */
  size?: 'default' | 'sm'
  /** Desactive le padding horizontal du contenu */
  padded?: boolean
  className?: string
}

export const ContentCard: React.FC<ContentCardProps> = ({
  title,
  description,
  children,
  action,
  footer,
  size = 'default',
  padded = true,
  className,
  ...rest
}) => {
  return (
    <Card size={size} className={className} {...rest}>
      {(title || description || action) && (
        <CardHeader>
          {action && <CardAction>{action}</CardAction>}
          {title && <CardTitle>{title}</CardTitle>}
          {description && <CardDescription>{description}</CardDescription>}
        </CardHeader>
      )}
      <CardContent className={padded ? undefined : 'px-0'}>{children}</CardContent>
      {footer && <CardFooter>{footer}</CardFooter>}
    </Card>
  )
}

ContentCard.displayName = 'ContentCard'
