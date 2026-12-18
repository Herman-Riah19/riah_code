import type { BadgeVariant } from '@/components/atoms/Badge'
import type { IconColor } from '@/components/atoms/Icon'
import type { JobStatus } from '@/types/job'

/**
 * Presentation contract shared by every job status indicator.
 *
 * Centralising labels, colors and icons keeps `JobMonitor`, job lists and
 * future dashboards visually consistent.
 */
export interface JobStatusPresentation {
  /** Libelle francais affiche a l'utilisateur. */
  label: string
  /** Variante du Badge atom. */
  badgeVariant: BadgeVariant
  /** Nom d'icone du registre Icon. */
  icon: string
  /** Couleur de l'icone. */
  iconColor: IconColor
  /** Classes de fond du conteneur d'icone. */
  iconBackground: string
  /** Vrai tant que le job peut encore progresser. */
  isActive: boolean
  /** Vrai lorsque le job a atteint un etat final. */
  isTerminal: boolean
}

const PENDING: JobStatusPresentation = {
  label: 'En attente',
  badgeVariant: 'muted',
  icon: 'clock-icon',
  iconColor: 'muted',
  iconBackground: 'bg-muted/50',
  isActive: true,
  isTerminal: false,
}

export const JOB_STATUS_PRESENTATION: Record<JobStatus, JobStatusPresentation> = {
  pending: PENDING,
  running: {
    label: 'En cours',
    badgeVariant: 'accent',
    icon: 'loader-icon',
    iconColor: 'accent',
    iconBackground: 'bg-accent/20',
    isActive: true,
    isTerminal: false,
  },
  completed: {
    label: 'Termine',
    badgeVariant: 'success',
    icon: 'check-circle-icon',
    iconColor: 'success',
    iconBackground: 'bg-green-100',
    isActive: false,
    isTerminal: true,
  },
  failed: {
    label: 'Echec',
    badgeVariant: 'error',
    icon: 'alert-circle-icon',
    iconColor: 'error',
    iconBackground: 'bg-red-100',
    isActive: false,
    isTerminal: true,
  },
  cancelled: {
    label: 'Annule',
    badgeVariant: 'default',
    icon: 'x-circle-icon',
    iconColor: 'muted',
    iconBackground: 'bg-muted/50',
    isActive: false,
    isTerminal: true,
  },
}

/** Returns the presentation for a status, falling back to `pending`. */
export function getJobStatusPresentation(status: JobStatus): JobStatusPresentation {
  return JOB_STATUS_PRESENTATION[status] ?? PENDING
}
