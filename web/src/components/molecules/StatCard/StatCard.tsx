import type React from 'react'
import { Badge } from '@/components/atoms/Badge'
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from '@/components/atoms/Card'
import { Text } from '@/components/atoms/Text'
import { Heading } from '@/components/atoms/Heading'

export interface StatCardProps {
  title: string
  value: string | number
  subtitle?: string
  trend?: {
    value: string
    isPositive: boolean
  }
  badge?: {
    variant: 'default' | 'accent' | 'success' | 'warning' | 'error' | 'muted'
    label: string
  }
  className?: string
}

export const StatCard: React.FC<StatCardProps> = ({
  title,
  value,
  subtitle,
  trend,
  badge,
  className,
}) => {
  return (
    <Card className={className}>
      <CardHeader>
        {badge && <Badge variant={badge.variant} size="sm">{badge.label}</Badge>}
        <CardTitle>{title}</CardTitle>
        {subtitle && <CardDescription>{subtitle}</CardDescription>}
      </CardHeader>
      <CardContent>
        <Heading level={3} size="2xl" weight="bold" color="default">
          {value}
        </Heading>
      </CardContent>
      {trend && (
        <CardFooter>
          <Text
            size="sm"
            weight="medium"
            color={trend.isPositive ? 'success' : 'error'}
            className="flex items-center gap-1"
          >
            {trend.isPositive ? '▲' : '▼'} {trend.value}
          </Text>
        </CardFooter>
      )}
    </Card>
  )
}

StatCard.displayName = 'StatCard'
