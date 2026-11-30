import type React from 'react'
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/atoms/Card'
import { Flex } from '@/components/atoms/Flex'
import { Icon } from '@/components/atoms/Icon'

export interface FeatureCardProps {
  icon?: string
  title: string
  description: string
  className?: string
}

export const FeatureCard: React.FC<FeatureCardProps> = ({
  icon,
  title,
  description,
  className,
}) => {
  return (
    <Card className={['p-6 transition-shadow hover:shadow-md', className].filter(Boolean).join(' ')}>
      <CardHeader>
        {icon && (
          <Flex
            align="center"
            justify="center"
            className="h-10 w-10 rounded-lg bg-accent text-accent-foreground"
          >
            <Icon name={icon} size="md" color="inherit" aria-hidden />
          </Flex>
        )}
        <CardTitle>{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
    </Card>
  )
}

FeatureCard.displayName = 'FeatureCard'
