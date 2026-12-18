import type React from 'react'
import { Box } from '@/components/atoms/Box'
import { Stack } from '@/components/atoms/Stack'
import { Flex } from '@/components/atoms/Flex'
import { Text } from '@/components/atoms/Text'
import { Button } from '@/components/atoms/Button'
import { Badge } from '@/components/atoms/Badge'
import { Icon } from '@/components/atoms/Icon'
import { ContentCard } from '@/components/molecules/ContentCard'
import { EmptyState } from '@/components/molecules/EmptyState'
import { MetaItem } from '@/components/molecules/MetaItem'
import { formatDate, formatNumber } from '@/utils/format'
import type { CheckpointInfo } from '@/types/training'

export interface TrainingCheckpointListProps {
  checkpoints: CheckpointInfo[]
  onRefresh?: () => void
  className?: string
}

/**
 * Organisme TrainingCheckpointList : liste des checkpoints sauvegardes.
 *
 * Affiche les metadonnees cles (step, epoch, loss, date, parametres) et met en
 * avant le meilleur checkpoint.
 */
export const TrainingCheckpointList: React.FC<TrainingCheckpointListProps> = ({
  checkpoints,
  onRefresh,
  className,
}) => (
  <ContentCard
    title="Checkpoints"
    description={`${checkpoints.length} sauvegarde(s)`}
    action={
      onRefresh ? (
        <Button
          variant="ghost"
          size="sm"
          onClick={onRefresh}
          leftIcon={<Icon name="refresh-cw-icon" size="sm" aria-hidden />}
        >
          Actualiser
        </Button>
      ) : undefined
    }
    className={className}
  >
    {checkpoints.length === 0 ? (
      <EmptyState
        icon="hard-drive-icon"
        title="Aucun checkpoint"
        description="Les checkpoints apparaitront pendant l'entrainement."
      />
    ) : (
      <Box className="divide-y divide-border">
        {checkpoints.map((checkpoint) => (
          <Box
            key={checkpoint.id}
            className="p-4 transition-colors hover:bg-muted/30"
          >
            <Flex align="center" justify="between" gap="md" wrap>
              <Flex align="center" gap="md" className="min-w-0 flex-1">
                <Flex
                  align="center"
                  justify="center"
                  className={[
                    'h-10 w-10 flex-shrink-0 rounded-lg',
                    checkpoint.isBest ? 'bg-yellow-100' : 'bg-muted/50',
                  ].join(' ')}
                >
                  <Icon
                    name={checkpoint.isBest ? 'sparkles-icon' : 'hard-drive-icon'}
                    size="md"
                    color={checkpoint.isBest ? 'warning' : 'muted'}
                    aria-hidden
                  />
                </Flex>
                <Stack spacing="xs" className="min-w-0">
                  <Flex align="center" gap="sm" wrap>
                    <Text
                      size="md"
                      weight="semibold"
                      color="default"
                      className="truncate"
                    >
                      {checkpoint.modelName ?? 'Model'} - Step{' '}
                      {formatNumber(checkpoint.step)}
                    </Text>
                    {checkpoint.isBest && (
                      <Badge variant="warning" size="sm">
                        Best
                      </Badge>
                    )}
                    <Badge variant="default" size="sm">
                      Epoch {checkpoint.epoch}
                    </Badge>
                  </Flex>
                  <Flex align="center" gap="md" wrap>
                    <MetaItem
                      icon="alert-circle-icon"
                      label="Loss"
                      value={checkpoint.loss.toFixed(4)}
                      mono
                    />
                    {checkpoint.valLoss !== null && (
                      <MetaItem
                        icon="check-circle-icon"
                        label="Val Loss"
                        value={checkpoint.valLoss.toFixed(4)}
                        mono
                      />
                    )}
                    <MetaItem
                      icon="calendar-icon"
                      value={formatDate(checkpoint.createdAt)}
                    />
                    <MetaItem
                      icon="cpu-icon"
                      value={`${formatNumber(checkpoint.modelConfig.nParams)} params`}
                    />
                  </Flex>
                </Stack>
              </Flex>
            </Flex>
          </Box>
        ))}
      </Box>
    )}
  </ContentCard>
)
