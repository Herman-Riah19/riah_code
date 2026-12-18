import type React from 'react'
import { Badge, type BadgeSize } from '@/components/atoms/Badge'
import { getJobStatusPresentation } from '@/utils/jobStatus'
import type { JobStatus } from '@/types/job'

export interface JobStatusBadgeProps {
  status: JobStatus
  size?: BadgeSize
  dot?: boolean
  className?: string
}

/**
 * Molecule JobStatusBadge : affiche le libelle et la couleur d'un statut de job.
 */
export const JobStatusBadge: React.FC<JobStatusBadgeProps> = ({
  status,
  size = 'sm',
  dot = true,
  className,
}) => {
  const presentation = getJobStatusPresentation(status)

  return (
    <Badge
      variant={presentation.badgeVariant}
      size={size}
      dot={dot}
      className={className}
    >
      {presentation.label}
    </Badge>
  )
}
