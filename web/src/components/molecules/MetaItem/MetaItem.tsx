import type React from 'react'
import { Flex } from '@/components/atoms/Flex'
import { Icon, type IconColor, type IconSize } from '@/components/atoms/Icon'
import { Text, type TextColor, type TextSize } from '@/components/atoms/Text'

export interface MetaItemProps {
  /** Nom d'icone affiche avant le libelle. */
  icon?: string
  iconColor?: IconColor
  iconSize?: IconSize
  /** Libelle optionnel suivi de deux-points. */
  label?: string
  /** Valeur affichee en gras. */
  value: React.ReactNode
  /** Force une police monospace pour les valeurs techniques. */
  mono?: boolean
  size?: TextSize
  labelColor?: TextColor
  className?: string
}

/**
 * Molecule MetaItem : ligne d'information iconne (icone + libelle + valeur).
 *
 * Factorise les repetitions `Icon + Text` utilisees dans les listes de jobs,
 * checkpoints, panneaux de configuration et en-tetes de metadonnees.
 */
export const MetaItem: React.FC<MetaItemProps> = ({
  icon,
  iconColor = 'muted',
  iconSize = 'xs',
  label,
  value,
  mono = false,
  size = 'sm',
  labelColor = 'muted',
  className,
}) => (
  <Flex
    align="center"
    gap="xs"
    className={['min-w-0', className].filter(Boolean).join(' ')}
  >
    {icon && <Icon name={icon} size={iconSize} color={iconColor} aria-hidden />}
    <Text size={size} color={labelColor} className="truncate">
      {label ? `${label}: ` : null}
      <Text
        as="span"
        size={size}
        weight="medium"
        color="default"
        mono={mono}
      >
        {value}
      </Text>
    </Text>
  </Flex>
)
