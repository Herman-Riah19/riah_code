import type React from 'react'
import { Flex } from '@/components/atoms/Flex'
import { Icon } from '@/components/atoms/Icon'
import { Spinner } from '@/components/atoms/Spinner'
import { getJobStatusPresentation } from '@/utils/jobStatus'
import type { JobStatus } from '@/types/job'

export type JobStatusIconSize = 'sm' | 'md' | 'lg'

export interface JobStatusIconProps {
  status: JobStatus
  size?: JobStatusIconSize
  className?: string
}

const CONTAINER_SIZE_MAP: Record<JobStatusIconSize, string> = {
  sm: 'h-8 w-8',
  md: 'h-10 w-10',
  lg: 'h-12 w-12',
}

const ICON_SIZE_MAP: Record<JobStatusIconSize, 'sm' | 'md' | 'lg'> = {
  sm: 'sm',
  md: 'md',
  lg: 'lg',
}

/**
 * Molecule JobStatusIcon : pastille d'icone coloree refletant l'etat d'un job.
 *
 * L'icone tourne via un Spinner superpose tant que le job est en cours.
 */
export const JobStatusIcon: React.FC<JobStatusIconProps> = ({
  status,
  size = 'md',
  className,
}) => {
  const presentation = getJobStatusPresentation(status)

  return (
    <Flex
      align="center"
      justify="center"
      aria-hidden
      className={[
        'relative flex-shrink-0 rounded-lg',
        CONTAINER_SIZE_MAP[size],
        presentation.iconBackground,
        className,
      ]
        .filter(Boolean)
        .join(' ')}
    >
      <Icon
        name={presentation.icon}
        size={ICON_SIZE_MAP[size]}
        color={presentation.iconColor}
        aria-hidden
      />
      {presentation.isActive && status === 'running' && (
        <Spinner size={ICON_SIZE_MAP[size]} color="accent" className="absolute" />
      )}
    </Flex>
  )
}
