import type React from 'react'
import { Box } from '@/components/atoms/Box'
import { Flex } from '@/components/atoms/Flex'
import { Stack } from '@/components/atoms/Stack'
import { Heading } from '@/components/atoms/Heading'
import { Text } from '@/components/atoms/Text'
import { Badge, type BadgeVariant } from '@/components/atoms/Badge'
import { Button } from '@/components/atoms/Button'

export interface PageHeaderAction {
  label: string
  onClick: () => void
  variant?: 'primary' | 'secondary' | 'outline' | 'ghost' | 'danger'
  isLoading?: boolean
  leftIcon?: React.ReactNode
  rightIcon?: React.ReactNode
}

export interface PageHeaderBadge {
  label: string
  variant?: BadgeVariant
}

export interface PageHeaderProps {
  eyebrow?: string
  title?: string
  subtitle?: string
  badge?: PageHeaderBadge
  actions?: PageHeaderAction[]
  className?: string
}

export const PageHeader: React.FC<PageHeaderProps> = ({
  eyebrow,
  title,
  subtitle,
  badge,
  actions = [],
  className,
}) => {
  const hasHeading = Boolean(eyebrow || title || subtitle || badge)

  return (
    <Box
      className={['w-full px-4 py-6 sm:px-6 lg:px-8', className].filter(Boolean).join(' ')}
      as="header"
    >
      <Flex align="start" justify="between" gap="md" wrap>
        {hasHeading && (
          <Stack spacing="sm">
            {(eyebrow || badge) && (
              <Flex align="center" gap="sm" wrap>
                {eyebrow && (
                  <Text size="xs" weight="semibold" color="accent" className="uppercase tracking-wide">
                    {eyebrow}
                  </Text>
                )}
                {badge && <Badge variant={badge.variant ?? 'default'}>{badge.label}</Badge>}
              </Flex>
            )}
            {title && (
              <Heading level={1} size="2xl" weight="bold" color="default">
                {title}
              </Heading>
            )}
            {subtitle && (
              <Text size="md" color="muted">
                {subtitle}
              </Text>
            )}
          </Stack>
        )}
        {actions.length > 0 && (
          <Flex align="center" justify="end" gap="sm" wrap>
            {actions.map((action, index) => (
              <Button
                key={index}
                variant={action.variant ?? 'primary'}
                onClick={action.onClick}
                isLoading={action.isLoading}
                leftIcon={action.leftIcon}
                rightIcon={action.rightIcon}
              >
                {action.label}
              </Button>
            ))}
          </Flex>
        )}
      </Flex>
    </Box>
  )
}
