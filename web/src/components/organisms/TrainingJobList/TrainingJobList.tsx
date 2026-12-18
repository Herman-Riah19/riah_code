import type React from 'react'
import { Box } from '@/components/atoms/Box'
import { Stack } from '@/components/atoms/Stack'
import { Flex } from '@/components/atoms/Flex'
import { Text } from '@/components/atoms/Text'
import { Button } from '@/components/atoms/Button'
import { Icon } from '@/components/atoms/Icon'
import { Badge } from '@/components/atoms/Badge'
import { Spinner } from '@/components/atoms/Spinner'
import { ProgressBar } from '@/components/atoms/ProgressBar'
import { ContentCard } from '@/components/molecules/ContentCard'
import { EmptyState } from '@/components/molecules/EmptyState'
import { Alert } from '@/components/molecules/Alert'
import { MetaItem } from '@/components/molecules/MetaItem'
import { JobStatusBadge } from '@/components/molecules/JobStatusBadge'
import { JobStatusIcon } from '@/components/molecules/JobStatusIcon'
import { formatDate, formatNumber } from '@/utils/format'
import type { TrainingJob } from '@/types/training'

export interface TrainingJobListProps {
  jobs: TrainingJob[]
  activeJobId?: string | null
  isLoading?: boolean
  onSelect: (job: TrainingJob) => void
  onCancel?: (jobId: string) => void
  onResume?: (jobId: string) => void
  onRefresh?: () => void
  className?: string
}

/**
 * Organisme TrainingJobList : historique des jobs d'entrainement.
 *
 * Presente chaque job avec son statut, sa progression, ses metadonnees et
 * les actions contextuelles (annulation, reprise).
 */
export const TrainingJobList: React.FC<TrainingJobListProps> = ({
  jobs,
  activeJobId,
  isLoading = false,
  onSelect,
  onCancel,
  onResume,
  onRefresh,
  className,
}) => (
  <ContentCard
    title="Historique des entrainements"
    description={`${jobs.length} job(s)`}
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
    {isLoading ? (
      <Flex align="center" justify="center" gap="sm" className="p-8">
        <Spinner size="md" />
        <Text color="muted">Chargement...</Text>
      </Flex>
    ) : jobs.length === 0 ? (
      <EmptyState
        icon="list-icon"
        title="Aucun entrainement"
        description="Lancez votre premier entrainement pour commencer."
      />
    ) : (
      <Box className="divide-y divide-border">
        {jobs.map((job) => {
          const modelLabel =
            job.config?.modelName ??
            job.config?.trainingConfig?.modelName ??
            'Entrainement'
          const isActive = job.status === 'running'
          const progressPercent = Math.min(
            100,
            Math.max(0, (job.progress?.progress ?? 0) * 100),
          )
          const nParams = job.config?.trainingConfig?.modelConfig?.nParams

          return (
            <Box
              key={job.id}
              className="cursor-pointer p-4 transition-colors hover:bg-muted/30"
              role="button"
              tabIndex={0}
              onClick={() => onSelect(job)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' || event.key === ' ') {
                  event.preventDefault()
                  onSelect(job)
                }
              }}
            >
              <Flex align="start" justify="between" gap="md">
                <Flex align="center" gap="md" className="min-w-0 flex-1">
                  <JobStatusIcon status={job.status} size="md" />
                  <Stack spacing="xs" className="min-w-0">
                    <Flex align="center" gap="sm" wrap>
                      <Text
                        size="md"
                        weight="semibold"
                        color="default"
                        className="truncate"
                      >
                        {modelLabel}
                      </Text>
                      <JobStatusBadge status={job.status} />
                      {activeJobId === job.id && (
                        <Badge variant="accent" size="sm">
                          Actif
                        </Badge>
                      )}
                    </Flex>
                    <Flex align="center" gap="md" wrap>
                      <MetaItem
                        icon="hash-icon"
                        value={`${formatNumber(job.progress?.step ?? 0)} / ${
                          job.progress?.maxSteps
                            ? formatNumber(job.progress.maxSteps)
                            : '?'
                        }`}
                        mono
                      />
                      <MetaItem
                        icon="calendar-icon"
                        value={formatDate(job.createdAt)}
                      />
                      {nParams ? (
                        <MetaItem
                          icon="cpu-icon"
                          value={`${formatNumber(nParams)} params`}
                        />
                      ) : null}
                    </Flex>
                  </Stack>
                </Flex>
                <Flex align="center" gap="sm">
                  {isActive && onCancel && (
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={(event) => {
                        event.stopPropagation()
                        onCancel(job.id)
                      }}
                      leftIcon={<Icon name="x-circle-icon" size="sm" aria-hidden />}
                    >
                      Annuler
                    </Button>
                  )}
                  {job.status === 'failed' && onResume && (
                    <Button
                      variant="primary"
                      size="sm"
                      onClick={(event) => {
                        event.stopPropagation()
                        onResume(job.id)
                      }}
                      leftIcon={<Icon name="rotate-cw-icon" size="sm" aria-hidden />}
                    >
                      Reprendre
                    </Button>
                  )}
                </Flex>
              </Flex>
              {isActive && (
                <ProgressBar
                  value={progressPercent}
                  max={100}
                  size="xs"
                  variant="accent"
                  label="Progression du job"
                  className="mt-3"
                />
              )}
              {job.error && (
                <Alert
                  variant="error"
                  message={job.error}
                  className="mt-2"
                />
              )}
            </Box>
          )
        })}
      </Box>
    )}
  </ContentCard>
)
