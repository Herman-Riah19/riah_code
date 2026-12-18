import type React from 'react'
import { Box } from '../Box'
import { Text } from '../Text'

export type ProgressBarSize = 'xs' | 'sm' | 'md' | 'lg'
export type ProgressBarVariant = 'accent' | 'success' | 'warning' | 'error' | 'muted'

export interface ProgressBarProps {
  /** Valeur courante de la progression. */
  value: number
  /** Valeur maximale. 100 par defaut. */
  max?: number
  /** Libelle accessible decrivant la progression. */
  label?: string
  /** Hauteur de la barre. */
  size?: ProgressBarSize
  /** Couleur de remplissage. */
  variant?: ProgressBarVariant
  /** Affiche le pourcentage a droite de la barre. */
  showValue?: boolean
  className?: string
}

const SIZE_MAP: Record<ProgressBarSize, string> = {
  xs: 'h-1',
  sm: 'h-1.5',
  md: 'h-2',
  lg: 'h-3',
}

const VARIANT_MAP: Record<ProgressBarVariant, string> = {
  accent: 'bg-accent',
  success: 'bg-green-500',
  warning: 'bg-yellow-500',
  error: 'bg-red-500',
  muted: 'bg-muted-foreground',
}

/**
 * Atome ProgressBar : barre de progression accessible et themeable.
 *
 * Utilisable pour les jobs, l'entrainement, les uploads ou tout suivi
 * de progression lineaire.
 */
export const ProgressBar: React.FC<ProgressBarProps> = ({
  value,
  max = 100,
  label,
  size = 'md',
  variant = 'accent',
  showValue = false,
  className,
}) => {
  const safeMax = Number.isFinite(max) && max > 0 ? max : 100
  const safeValue = Number.isFinite(value) ? value : 0
  const percent = Math.min(100, Math.max(0, (safeValue / safeMax) * 100))

  return (
    <Box
      className={['flex w-full items-center gap-2', className].filter(Boolean).join(' ')}
    >
      <Box
        role="progressbar"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(percent)}
        className={[
          'w-full overflow-hidden rounded-full bg-muted',
          SIZE_MAP[size],
        ].join(' ')}
      >
        <Box
          className={[
            'h-full rounded-full transition-all duration-500',
            VARIANT_MAP[variant],
          ].join(' ')}
          style={{ width: `${percent}%` }}
        />
      </Box>
      {showValue && (
        <Text size="xs" color="muted" className="font-mono tabular-nums">
          {percent.toFixed(0)}%
        </Text>
      )}
    </Box>
  )
}
