import type React from 'react'
import { Box } from '@/components/atoms/Box'
import { StatCard, type StatCardProps } from '../StatCard'
import { StatTile, type StatTileProps } from '../StatTile'

export interface StatGridItem {
  /** Cle React stable optionnelle. */
  key?: string
  /** Libelle de la metrique. */
  label: string
  /** Valeur principale. */
  value: string | number
  /** Indication secondaire (sous-titre en carte, hint en tuile). */
  hint?: string
  /** Badge optionnel (variante carte uniquement). */
  badge?: StatCardProps['badge']
  /** Tendance optionnelle (variante carte uniquement). */
  trend?: StatCardProps['trend']
  /** Taille de la valeur (variante tuile uniquement). */
  valueSize?: StatTileProps['valueSize']
}

export interface StatGridProps {
  items: StatGridItem[]
  /** `card` utilise StatCard, `tile` utilise StatTile. */
  variant?: 'card' | 'tile'
  /** Nombre de colonnes sur grand ecran. */
  columns?: 1 | 2 | 3 | 4
  className?: string
}

const COLUMNS_MAP: Record<1 | 2 | 3 | 4, string> = {
  1: 'grid-cols-1',
  2: 'grid-cols-1 sm:grid-cols-2',
  3: 'grid-cols-1 sm:grid-cols-2 lg:grid-cols-3',
  4: 'grid-cols-1 sm:grid-cols-2 lg:grid-cols-4',
}

/**
 * Molecule StatGrid : grille responsive de metriques.
 *
 * Centralise la repetition `map` + classes de grille utilisee par les
 * tableaux de bord, et propose deux presentations (`StatCard` ou `StatTile`).
 */
export const StatGrid: React.FC<StatGridProps> = ({
  items,
  variant = 'card',
  columns = 4,
  className,
}) => (
  <Box
    className={['w-full grid gap-4', COLUMNS_MAP[columns], className]
      .filter(Boolean)
      .join(' ')}
  >
    {items.map((item, index) =>
      variant === 'card' ? (
        <StatCard
          key={item.key ?? `${item.label}-${index}`}
          title={item.label}
          value={item.value}
          subtitle={item.hint}
          badge={item.badge}
          trend={item.trend}
        />
      ) : (
        <StatTile
          key={item.key ?? `${item.label}-${index}`}
          label={item.label}
          value={item.value}
          hint={item.hint}
          valueSize={item.valueSize}
        />
      ),
    )}
  </Box>
)
