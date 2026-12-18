import { Box } from '@/components/atoms/Box'
import { Stack } from '@/components/atoms/Stack'
import { Flex } from '@/components/atoms/Flex'
import { Text } from '@/components/atoms/Text'
import { Heading } from '@/components/atoms/Heading'
import { Button } from '@/components/atoms/Button'
import { Divider } from '@/components/atoms/Divider'
import { ContentCard } from '@/components/molecules/ContentCard'
import { EmptyState } from '@/components/molecules/EmptyState'
import { StatGrid } from '@/components/molecules/StatGrid'
import { JobMonitor } from '@/components/organisms/JobMonitor'
import {
  formatCompactNumber,
  formatDuration,
  formatEffectiveTokensPerStep,
  formatNumber,
  formatPerplexity,
} from '@/utils/format'
import type { TrainingConfig, TrainingJob } from '@/types/training'
import type { JobConfigField, MonitorableJob } from '@/types/job'

const TRAIN_CONFIG_FIELDS: JobConfigField[] = [
  { key: 'modelName', label: 'Modele', icon: 'sparkles-icon' },
  { key: 'batchSize', label: 'Batch size', icon: 'database-icon' },
  { key: 'seqLen', label: 'Seq length', icon: 'hash-icon' },
  { key: 'maxSteps', label: 'Max steps', icon: 'loader-icon' },
  { key: 'lr', label: 'Learning rate', icon: 'trending-up-icon' },
  { key: 'dtype', label: 'Precision', icon: 'cpu-icon' },
  { key: 'optimizer', label: 'Optimizer', icon: 'settings-icon' },
  { key: 'scheduler', label: 'Scheduler', icon: 'bar-chart-icon' },
]

const TRAIN_PROGRESS_LABELS: Record<string, string> = {
  step: 'Step actuel',
  epoch: 'Epoch',
  progress: 'Progression',
  loss: 'Loss (train)',
  perplexity: 'Perplexite',
  bestValLoss: 'Best Val Loss',
  tokensSeen: 'Tokens vus',
  tokensPerSecond: 'Debit (tok/s)',
  elapsedSeconds: 'Duree (s)',
  etaSeconds: 'Temps restant (s)',
  learningRate: 'Learning rate',
}

export interface TrainingDashboardProps {
  job: TrainingJob | null
  isStreaming: boolean
  onStart?: () => void
  onCancel?: () => void
  onResume?: () => void
  onDismiss?: () => void
  className?: string
}

function formatBillionTarget(config: TrainingConfig): string {
  const batchSize = config.microBatchSize ?? config.batchSize
  if (!batchSize || !config.seqLen || !config.maxSteps) return 'N/A'
  const tokensPerStep =
    batchSize * config.seqLen * (config.gradientAccumulationSteps ?? 1)
  return formatCompactNumber(tokensPerStep * config.maxSteps)
}

function formatLoss(loss: number | null | undefined): string {
  if (loss === null || loss === undefined || !Number.isFinite(loss)) return 'N/A'
  return loss.toFixed(4)
}

export function TrainingDashboard({
  job,
  isStreaming,
  onStart,
  onCancel,
  onResume,
  onDismiss,
  className,
}: TrainingDashboardProps) {
  if (!job) {
    return (
      <ContentCard className={className}>
        <EmptyState
          icon="bar-chart-icon"
          title="Aucun entrainement en cours"
          description="Lancez un nouvel entrainement ou selectionnez un job existant pour voir les metriques en temps reel."
          actions={
            onStart
              ? [
                  {
                    label: 'Demarrer un entrainement',
                    onClick: onStart,
                    variant: 'primary',
                  },
                ]
              : []
          }
        />
      </ContentCard>
    )
  }

  const trainingConfig = job.config?.trainingConfig
  const progress = job.progress
  const isActive = job.status === 'pending' || job.status === 'running'

  const monitorableJob: MonitorableJob = {
    ...job,
    config: {
      ...(trainingConfig ?? {}),
      ...(job.config?.modelName ? { modelName: job.config.modelName } : {}),
    },
  }

  const performanceItems = [
    {
      key: 'ppl-train',
      label: 'Perplexite (train)',
      value: formatPerplexity(progress.perplexity, progress.loss),
    },
    {
      key: 'ppl-val',
      label: 'Perplexite (val)',
      value: formatPerplexity(null, progress.bestValLoss),
    },
    {
      key: 'final-loss',
      label: 'Loss final',
      value: formatLoss(job.result?.finalLoss ?? progress.loss),
    },
    {
      key: 'steps',
      label: 'Steps effectues',
      value: formatNumber(job.result?.steps ?? progress.step),
    },
    {
      key: 'tokens',
      label: 'Tokens totaux',
      value: formatNumber(job.result?.tokensSeen ?? progress.tokensSeen),
    },
    {
      key: 'throughput',
      label: 'Debit',
      value: progress.tokensPerSecond
        ? `${formatNumber(Math.round(progress.tokensPerSecond))} tok/s`
        : 'N/A',
    },
    {
      key: 'duration',
      label: 'Duree',
      value: formatDuration(job.result?.elapsedSeconds ?? progress.elapsedSeconds),
    },
    {
      key: 'eta',
      label: 'Temps restant (est.)',
      value: formatDuration(progress.etaSeconds),
    },
  ]

  return (
    <ContentCard className={['overflow-hidden', className].filter(Boolean).join(' ')}>
      <JobMonitor
        job={monitorableJob}
        title="Entrainement"
        progressLabels={TRAIN_PROGRESS_LABELS}
        configFields={TRAIN_CONFIG_FIELDS}
        onResume={onResume}
        onDismiss={onDismiss}
        embedded
      />

      <Divider />

      {(isActive || isStreaming) && (
        <Box className="bg-accent/5 px-6 py-3">
          <Flex align="center" justify="between" gap="md">
            <Flex align="center" gap="sm">
              <Box
                className="h-2 w-2 rounded-full bg-accent animate-pulse"
                aria-hidden="true"
              />
              <Text size="sm" weight="medium" color="accent">
                {isStreaming ? 'Flux en direct actif' : 'Entrainement en cours...'}
              </Text>
            </Flex>
            {isActive && onCancel && (
              <Button variant="danger" size="sm" onClick={onCancel}>
                Annuler
              </Button>
            )}
          </Flex>
        </Box>
      )}

      {trainingConfig && (
        <Box className="px-6 pb-6">
          <Divider className="my-4" />
          <Stack spacing="md">
            <Heading level={3} size="md" weight="semibold">
              Donnees d'entrainement
            </Heading>
            <StatGrid
              variant="tile"
              columns={4}
              items={[
                {
                  key: 'train-shards',
                  label: 'Shards train',
                  value: trainingConfig.trainShards?.length ?? 0,
                },
                {
                  key: 'val-shards',
                  label: 'Shards val',
                  value: trainingConfig.valShards?.length ?? 0,
                },
                {
                  key: 'effective-batch',
                  label: 'Batch effectif',
                  value: formatEffectiveTokensPerStep(
                    trainingConfig.microBatchSize ?? trainingConfig.batchSize,
                    trainingConfig.seqLen,
                    trainingConfig.gradientAccumulationSteps,
                  ),
                },
                {
                  key: 'grad-accum',
                  label: 'Gradient accum.',
                  value: trainingConfig.gradientAccumulationSteps ?? 1,
                },
                {
                  key: 'tokens-per-step',
                  label: 'Tokens/step (est.)',
                  value: formatEffectiveTokensPerStep(
                    trainingConfig.batchSize,
                    trainingConfig.seqLen,
                  ),
                },
                {
                  key: 'coverage',
                  label: 'Couverture 1B+ tokens',
                  value: formatBillionTarget(trainingConfig),
                },
              ]}
            />
          </Stack>
        </Box>
      )}

      {(progress.step > 0 || job.result !== null) && (
        <Box className="px-6 pb-6">
          <Divider className="my-4" />
          <Stack spacing="md">
            <Heading level={3} size="md" weight="semibold">
              Performance du modele
            </Heading>
            <StatGrid
              variant="tile"
              columns={4}
              items={performanceItems.map((item) => ({
                ...item,
                valueSize: 'xl' as const,
              }))}
            />
          </Stack>
        </Box>
      )}

      <Box className="px-6 pb-6">
        <Divider className="my-4" />
        <Stack spacing="md">
          <Heading level={3} size="md" weight="semibold">
            Evaluation qualitative
          </Heading>
          <Text size="sm" color="muted">
            Genere un echantillon de texte a partir du meilleur checkpoint du job
            pour juger visuellement la progression du modele. La perplexite et le
            debit mesures sont affiches dans le panneau de performance ci-dessus.
          </Text>
        </Stack>
      </Box>
    </ContentCard>
  )
}
