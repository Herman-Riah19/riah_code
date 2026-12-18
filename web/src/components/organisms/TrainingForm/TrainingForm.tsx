import type React from 'react'
import { Box } from '@/components/atoms/Box'
import { Stack } from '@/components/atoms/Stack'
import { Flex } from '@/components/atoms/Flex'
import { Text } from '@/components/atoms/Text'
import { Button } from '@/components/atoms/Button'
import { Icon } from '@/components/atoms/Icon'
import { ContentCard } from '@/components/molecules/ContentCard'
import { SelectField } from '@/components/molecules/SelectField'
import { TextField } from '@/components/molecules/TextField'
import { MetaItem } from '@/components/molecules/MetaItem'
import {
  formatBillionProgress,
  formatTokensPerStep,
  formatTotalTokens,
} from '@/utils/format'

export type TrainingFormDtype = 'fp32' | 'fp16' | 'bf16'

export type TrainingFormField =
  | 'preset'
  | 'modelName'
  | 'batchSize'
  | 'seqLen'
  | 'maxSteps'
  | 'lr'
  | 'warmupSteps'
  | 'evalInterval'
  | 'checkpointInterval'
  | 'dtype'

export interface TrainingFormValues {
  preset: string
  modelName: string
  batchSize: number
  seqLen: number
  maxSteps: number
  lr: number
  warmupSteps: number
  evalInterval: number
  checkpointInterval: number
  dtype: TrainingFormDtype
}

export interface TrainingFormProps {
  values: TrainingFormValues
  isSubmitting?: boolean
  onChange: (field: TrainingFormField, value: string | number) => void
  onSubmit: () => void
  className?: string
}

const PRESET_OPTIONS = [
  { value: 'tiny', label: 'Tiny (test)' },
  { value: 'mini', label: 'Mini ~18M (RTX 8 Go)' },
  { value: '125M', label: '125M parametres' },
  { value: '350M', label: '350M parametres' },
  { value: '760M', label: '760M parametres' },
  { value: '1.3B', label: '1.3B parametres' },
]

const DTYPE_OPTIONS = [
  { value: 'fp32', label: 'FP32 (CPU)' },
  { value: 'fp16', label: 'FP16 (GPU)' },
  { value: 'bf16', label: 'BF16 (GPU, recommande)' },
]

/**
 * Organisme TrainingForm : formulaire generique de configuration d'un
 * entrainement (architecture, hyperparametres et estimation d'echelle).
 */
export const TrainingForm: React.FC<TrainingFormProps> = ({
  values,
  isSubmitting = false,
  onChange,
  onSubmit,
  className,
}) => (
  <ContentCard
    title="Nouvel entrainement"
    description="Configurez l'architecture et les hyperparametres"
    className={className}
  >
    <Stack spacing="lg">
      <Flex wrap gap="lg">
        <SelectField
          label="Preset d'architecture"
          options={PRESET_OPTIONS}
          value={values.preset}
          onChange={(event) => onChange('preset', event.target.value)}
          containerClassName="flex-1 min-w-[200px]"
        />
        <TextField
          label="Nom du modele"
          value={values.modelName}
          onChange={(event) => onChange('modelName', event.target.value)}
          placeholder="default"
          containerClassName="flex-1 min-w-[200px]"
        />
        <SelectField
          label="Precision"
          options={DTYPE_OPTIONS}
          value={values.dtype}
          onChange={(event) => onChange('dtype', event.target.value)}
          containerClassName="flex-1 min-w-[150px]"
        />
      </Flex>

      <Flex wrap gap="lg">
        <TextField
          label="Batch size"
          type="number"
          value={values.batchSize}
          onChange={(event) =>
            onChange('batchSize', parseInt(event.target.value, 10) || 0)
          }
          min={1}
          max={4096}
          containerClassName="flex-1 min-w-[150px]"
        />
        <TextField
          label="Sequence length"
          type="number"
          value={values.seqLen}
          onChange={(event) =>
            onChange('seqLen', parseInt(event.target.value, 10) || 0)
          }
          min={8}
          max={8192}
          containerClassName="flex-1 min-w-[150px]"
        />
        <TextField
          label="Max steps"
          type="number"
          value={values.maxSteps}
          onChange={(event) =>
            onChange('maxSteps', parseInt(event.target.value, 10) || 0)
          }
          min={1}
          max={10_000_000}
          containerClassName="flex-1 min-w-[150px]"
        />
        <TextField
          label="Learning rate"
          type="number"
          step="0.000001"
          value={values.lr}
          onChange={(event) =>
            onChange('lr', parseFloat(event.target.value) || 0)
          }
          min={0}
          containerClassName="flex-1 min-w-[150px]"
        />
      </Flex>

      <Flex wrap gap="lg">
        <TextField
          label="Warmup steps"
          type="number"
          value={values.warmupSteps}
          onChange={(event) =>
            onChange('warmupSteps', parseInt(event.target.value, 10) || 0)
          }
          min={0}
          containerClassName="flex-1 min-w-[150px]"
        />
        <TextField
          label="Eval interval"
          type="number"
          value={values.evalInterval}
          onChange={(event) =>
            onChange('evalInterval', parseInt(event.target.value, 10) || 0)
          }
          min={0}
          containerClassName="flex-1 min-w-[150px]"
        />
        <TextField
          label="Checkpoint interval"
          type="number"
          value={values.checkpointInterval}
          onChange={(event) =>
            onChange('checkpointInterval', parseInt(event.target.value, 10) || 0)
          }
          min={0}
          containerClassName="flex-1 min-w-[150px]"
        />
      </Flex>

      <Box className="rounded-lg border border-border bg-muted/50 p-4">
        <Stack spacing="sm">
          <Text size="sm" weight="semibold" color="muted">
            Estimation de l'echelle
          </Text>
          <Flex wrap gap="md">
            <MetaItem
              icon="database-icon"
              label="Tokens/step"
              value={formatTokensPerStep(values.batchSize, values.seqLen)}
              mono
            />
            <MetaItem
              icon="trending-up-icon"
              label="Total estime"
              value={formatTotalTokens(
                values.batchSize,
                values.seqLen,
                values.maxSteps,
              )}
              mono
            />
            <MetaItem
              icon="target-icon"
              label="Couverture 1B+ tokens"
              value={formatBillionProgress(
                values.batchSize,
                values.seqLen,
                values.maxSteps,
              )}
              mono
            />
          </Flex>
        </Stack>
      </Box>

      <Flex>
        <Button
          variant="primary"
          size="lg"
          leftIcon={<Icon name="play-icon" size="md" aria-hidden />}
          onClick={onSubmit}
          disabled={isSubmitting}
          isLoading={isSubmitting}
          className="w-full sm:w-auto"
        >
          {isSubmitting ? 'Initialisation...' : "Lancer l'entrainement"}
        </Button>
      </Flex>
    </Stack>
  </ContentCard>
)
