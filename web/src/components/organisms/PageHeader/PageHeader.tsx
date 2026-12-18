import type React from 'react'
import { Box } from '@/components/atoms/Box'
import { Flex } from '@/components/atoms/Flex'
import { Button } from '@/components/atoms/Button'

export interface PageHeaderAction {
  label: string
  onClick: () => void
  variant?: 'primary' | 'secondary' | 'outline' | 'ghost' | 'danger'
  isLoading?: boolean
  leftIcon?: React.ReactNode
  rightIcon?: React.ReactNode
}

export interface PageHeaderProps {
  actions?: PageHeaderAction[]
  className?: string
}

export const PageHeader: React.FC<PageHeaderProps> = ({
  actions = [],
  className,
}) => {
  return (
    <Box className={['w-full px-4 py-6 sm:px-6 lg:px-8', className].filter(Boolean).join(' ')} as="header">
      {actions.length > 0 && (
        <Flex align="center" justify="end" gap="sm" wrap className="pt-4">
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
    </Box>
  )
}