import type React from 'react'
import { Box } from '@/components/atoms/Box'
import { Stack } from '@/components/atoms/Stack'
import { Flex } from '@/components/atoms/Flex'
import { Text } from '@/components/atoms/Text'
import { Button } from '@/components/atoms/Button'
import { Icon } from '@/components/atoms/Icon'
import { Badge } from '@/components/atoms/Badge'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/atoms/Table'
import { Alert } from '@/components/molecules/Alert'
import { ContentCard } from '@/components/molecules/ContentCard'
import { EmptyState } from '@/components/molecules/EmptyState'
import { SelectField } from '@/components/molecules/SelectField'
import { StatGrid } from '@/components/molecules/StatGrid'
import { TextField } from '@/components/molecules/TextField'
import { TextareaField } from '@/components/molecules/TextareaField'
import { formatDate, formatDuration, formatNumber, formatPerplexity } from '@/utils/format'
import type { CheckpointInfo, GenerationOutput } from '@/types/training'
import type {
  CheckpointComparisonEntry,
  EvaluationMode,
  EvaluationReport,
  FinishReason,
} from '@/types/evaluation'

const DEFAULT_SUGGESTIONS = [
  "Qui est Jesus-Christ ?",
  "Que raconte le livre de la Genese ?",
  "Resume la vie de Jesus selon les visions de Maria Valtorta.",
  "Que sais-tu sur Madagascar ?",
  "Inona ny vaovao momba an'i Madagasikara ?",
  "Miteny malagasy ve ianao ?",
]

const MODE_OPTIONS = [
  { value: 'qualitative', label: 'Qualitative (generation libre)' },
  { value: 'quantitative', label: 'Quantitative (loss / perplexite)' },
  { value: 'prompts', label: 'Suite de prompts de reference' },
]

const FINISH_REASON_VARIANT: Record<FinishReason, 'success' | 'default' | 'warning'> = {
  eos: 'success',
  maxTokens: 'default',
  stop: 'warning',
}

export interface TrainingEvaluationPanelProps {
  hasActiveJob: boolean
  prompt: string
  result: GenerationOutput | null
  isEvaluating?: boolean
  suggestions?: string[]
  mode?: EvaluationMode
  checkpoints?: CheckpointInfo[]
  selectedCheckpointId?: string
  evalSteps?: number
  batchSize?: number
  stride?: number
  report?: EvaluationReport | null
  history?: EvaluationReport[]
  promptsText?: string
  error?: string | null
  comparison?: CheckpointComparisonEntry[]
  onPromptChange: (value: string) => void
  onEvaluate: () => void
  onSuggestionSelect: (value: string) => void
  onModeChange?: (mode: EvaluationMode) => void
  onCheckpointChange?: (checkpointId: string) => void
  onEvalStepsChange?: (value: number) => void
  onBatchSizeChange?: (value: number) => void
  onStrideChange?: (value: number) => void
  onPromptsTextChange?: (value: string) => void
  onRunQuantitative?: () => void
  onRunPromptSuite?: () => void
  onDismissError?: () => void
  className?: string
}

function reportTypeLabel(report: EvaluationReport): string {
  if (report.promptResults.length > 0) return 'Suite de prompts'
  if (report.evalLoss !== null) return 'Quantitative'
  return 'Evaluation'
}

/**
 * Organisme TrainingEvaluationPanel : evaluation qualitative, quantitative et
 * par suite de prompts d'un checkpoint de job, avec historique et comparaison.
 */
export const TrainingEvaluationPanel: React.FC<TrainingEvaluationPanelProps> = ({
  hasActiveJob,
  prompt,
  result,
  isEvaluating = false,
  suggestions = DEFAULT_SUGGESTIONS,
  mode = 'qualitative',
  checkpoints = [],
  selectedCheckpointId = '',
  evalSteps = 50,
  batchSize = 8,
  stride = 0,
  report = null,
  history = [],
  promptsText = '',
  error = null,
  comparison = [],
  onPromptChange,
  onEvaluate,
  onSuggestionSelect,
  onModeChange,
  onCheckpointChange,
  onEvalStepsChange,
  onBatchSizeChange,
  onStrideChange,
  onPromptsTextChange,
  onRunQuantitative,
  onRunPromptSuite,
  onDismissError,
  className,
}) => {
  const checkpointOptions = [
    { value: '', label: 'Automatique (meilleur checkpoint du job)' },
    ...checkpoints.map((checkpoint) => ({
      value: checkpoint.id,
      label: `${checkpoint.isBest ? '★ ' : ''}${checkpoint.modelName ?? 'Model'} - step ${formatNumber(checkpoint.step)} (${checkpoint.id})`,
    })),
  ]

  const handleRun = () => {
    if (mode === 'quantitative') {
      onRunQuantitative?.()
      return
    }
    if (mode === 'prompts') {
      onRunPromptSuite?.()
      return
    }
    onEvaluate()
  }

  return (
    <ContentCard
      title="Evaluation du modele"
      description="Evaluez le checkpoint du job selectionne : generation, loss/perplexite ou suite de prompts"
      className={className}
    >
      {!hasActiveJob ? (
        <EmptyState
          icon="search-icon"
          title="Aucun job selectionne"
          description="Selectionnez un entrainement termine pour evaluer son modele."
        />
      ) : (
        <Stack spacing="lg">
          {error && (
            <Alert
              variant="error"
              title="Erreur d'evaluation"
              message={error}
              onDismiss={onDismissError}
            />
          )}

          <Flex wrap gap="lg">
            <SelectField
              label="Mode d'evaluation"
              options={MODE_OPTIONS}
              value={mode}
              onChange={(event) => onModeChange?.(event.target.value as EvaluationMode)}
              containerClassName="flex-1 min-w-[240px]"
            />
            <SelectField
              label="Checkpoint"
              options={checkpointOptions}
              value={
                checkpointOptions.some((option) => option.value === selectedCheckpointId)
                  ? selectedCheckpointId
                  : ''
              }
              onChange={(event) => onCheckpointChange?.(event.target.value)}
              containerClassName="flex-1 min-w-[280px]"
            />
          </Flex>

          {mode === 'qualitative' && (
            <>
              <TextField
                label="Prompt de test"
                value={prompt}
                onChange={(event) => onPromptChange(event.target.value)}
                placeholder="Entrez une question pour tester le modele..."
              />
              <Flex align="center" gap="md" wrap>
                <Button
                  variant="primary"
                  size="md"
                  leftIcon={<Icon name="search-icon" size="sm" aria-hidden />}
                  onClick={handleRun}
                  disabled={isEvaluating}
                  isLoading={isEvaluating}
                >
                  {isEvaluating ? 'Generation...' : 'Generer une reponse'}
                </Button>
                {result && (
                  <Badge variant="success" size="md" dot>
                    Reponse generee ({formatNumber(result.generatedTokens)} tokens)
                  </Badge>
                )}
              </Flex>
              {result && (
                <Box className="rounded-lg border border-border bg-muted/50 p-4">
                  <Flex align="center" justify="between" gap="md" className="mb-2">
                    <Text size="sm" weight="semibold" color="muted">
                      Reponse du modele
                    </Text>
                    <Text size="xs" color="muted" className="font-mono">
                      Checkpoint: {result.checkpointId}
                    </Text>
                  </Flex>
                  <Text
                    size="md"
                    color="default"
                    className="whitespace-pre-wrap font-mono"
                  >
                    {result.completion}
                  </Text>
                </Box>
              )}
              <Box className="border-t border-border pt-4">
                <Text size="sm" color="muted" className="mb-2">
                  Suggestions de prompts d'evaluation (alignees sur le corpus)
                </Text>
                <Flex wrap gap="sm">
                  {suggestions.map((suggestion) => (
                    <Button
                      key={suggestion}
                      variant="ghost"
                      size="sm"
                      onClick={() => onSuggestionSelect(suggestion)}
                      className="max-w-full whitespace-normal px-3 py-1.5 text-left"
                      style={{ height: 'auto' }}
                    >
                      {suggestion}
                    </Button>
                  ))}
                </Flex>
              </Box>
            </>
          )}

          {mode === 'quantitative' && (
            <>
              <Flex wrap gap="lg">
                <TextField
                  label="Eval steps (max batches)"
                  type="number"
                  value={evalSteps}
                  onChange={(event) =>
                    onEvalStepsChange?.(parseInt(event.target.value, 10) || 0)
                  }
                  min={1}
                  max={100000}
                  containerClassName="flex-1 min-w-[160px]"
                />
                <TextField
                  label="Batch size"
                  type="number"
                  value={batchSize}
                  onChange={(event) =>
                    onBatchSizeChange?.(parseInt(event.target.value, 10) || 0)
                  }
                  min={1}
                  max={4096}
                  containerClassName="flex-1 min-w-[160px]"
                />
                <TextField
                  label="Stride"
                  type="number"
                  value={stride}
                  onChange={(event) =>
                    onStrideChange?.(parseInt(event.target.value, 10) || 0)
                  }
                  min={0}
                  max={8192}
                  helperText="0 = fenetres sans recouvrement (stride = seqLen)."
                  containerClassName="flex-1 min-w-[200px]"
                />
              </Flex>
              <Flex align="center" gap="md" wrap>
                <Button
                  variant="primary"
                  size="md"
                  leftIcon={<Icon name="bar-chart-icon" size="sm" aria-hidden />}
                  onClick={handleRun}
                  disabled={isEvaluating}
                  isLoading={isEvaluating}
                >
                  {isEvaluating ? 'Evaluation...' : 'Calculer loss & perplexite'}
                </Button>
              </Flex>
            </>
          )}

          {mode === 'prompts' && (
            <>
              <TextareaField
                label="Prompts de reference (un par ligne)"
                value={promptsText}
                onChange={(event) => onPromptsTextChange?.(event.target.value)}
                minRows={4}
                placeholder="Un prompt par ligne..."
              />
              <Flex align="center" gap="md" wrap>
                <Button
                  variant="primary"
                  size="md"
                  leftIcon={<Icon name="list-icon" size="sm" aria-hidden />}
                  onClick={handleRun}
                  disabled={isEvaluating}
                  isLoading={isEvaluating}
                >
                  {isEvaluating ? 'Generation de la suite...' : 'Lancer la suite de prompts'}
                </Button>
              </Flex>
            </>
          )}

          {report && report.evalLoss !== null && (
            <Stack spacing="md">
              <Text size="sm" weight="semibold" color="muted">
                Resultat quantitatif
              </Text>
              <StatGrid
                variant="tile"
                columns={4}
                items={[
                  {
                    key: 'loss',
                    label: 'Eval loss',
                    value: report.evalLoss.toFixed(4),
                  },
                  {
                    key: 'perplexity',
                    label: 'Perplexite',
                    value: formatPerplexity(report.perplexity, report.evalLoss),
                  },
                  {
                    key: 'tokens',
                    label: 'Tokens evalues',
                    value: formatNumber(report.tokensEvaluated),
                  },
                  {
                    key: 'duration',
                    label: 'Duree',
                    value: formatDuration(report.durationSeconds),
                  },
                ]}
              />
              <Flex wrap gap="md">
                <Text size="xs" color="muted" className="font-mono">
                  Checkpoint: {report.checkpointId}
                </Text>
                <Text size="xs" color="muted" className="font-mono">
                  Batches: {formatNumber(report.evalSteps)}
                </Text>
                <Text size="xs" color="muted" className="font-mono">
                  Batch size: {formatNumber(report.batchSize)}
                </Text>
                {report.stride !== null && (
                  <Text size="xs" color="muted" className="font-mono">
                    Stride: {formatNumber(report.stride)}
                  </Text>
                )}
                <Text size="xs" color="muted">
                  {formatDate(report.createdAt)}
                </Text>
              </Flex>
            </Stack>
          )}

          {report && report.promptResults.length > 0 && (
            <Stack spacing="md">
              <Flex align="center" justify="between" gap="md" wrap>
                <Text size="sm" weight="semibold" color="muted">
                  Resultats de la suite de prompts
                </Text>
                <Badge variant="accent" size="sm">
                  {report.promptResults.length} prompt(s)
                </Badge>
              </Flex>
              {report.promptResults.map((promptResult, index) => (
                <Box
                  key={`${promptResult.prompt}-${index}`}
                  className="rounded-lg border border-border bg-muted/50 p-4"
                >
                  <Flex align="center" justify="between" gap="md" className="mb-2" wrap>
                    <Text size="sm" weight="semibold" color="default">
                      {promptResult.prompt}
                    </Text>
                    <Flex align="center" gap="sm" wrap>
                      <Badge
                        variant={FINISH_REASON_VARIANT[promptResult.finishReason]}
                        size="sm"
                      >
                        {promptResult.finishReason}
                      </Badge>
                      <Text size="xs" color="muted" className="font-mono">
                        {formatNumber(promptResult.generatedTokens)} tokens
                      </Text>
                    </Flex>
                  </Flex>
                  <Text
                    size="sm"
                    color="default"
                    className="whitespace-pre-wrap font-mono"
                  >
                    {promptResult.completion}
                  </Text>
                </Box>
              ))}
            </Stack>
          )}

          {history.length > 0 && (
            <Box className="border-t border-border pt-4">
              <Text size="sm" weight="semibold" color="muted" className="mb-2">
                Historique des evaluations ({history.length})
              </Text>
              <Box className="overflow-auto rounded-lg border border-border">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Date</TableHead>
                      <TableHead>Checkpoint</TableHead>
                      <TableHead>Type</TableHead>
                      <TableHead>Loss</TableHead>
                      <TableHead>Perplexite</TableHead>
                      <TableHead>Tokens</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {history.map((entry) => (
                      <TableRow key={entry.evaluationId}>
                        <TableCell>{formatDate(entry.createdAt)}</TableCell>
                        <TableCell className="font-mono">{entry.checkpointId}</TableCell>
                        <TableCell>{reportTypeLabel(entry)}</TableCell>
                        <TableCell className="font-mono">
                          {entry.evalLoss !== null ? entry.evalLoss.toFixed(4) : '-'}
                        </TableCell>
                        <TableCell className="font-mono">
                          {formatPerplexity(entry.perplexity, entry.evalLoss)}
                        </TableCell>
                        <TableCell className="font-mono">
                          {formatNumber(entry.tokensEvaluated)}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </Box>
            </Box>
          )}

          {comparison.length > 0 && (
            <Box className="border-t border-border pt-4">
              <Text size="sm" weight="semibold" color="muted" className="mb-2">
                Comparaison des checkpoints (classe par val loss)
              </Text>
              <Box className="overflow-auto rounded-lg border border-border">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Rang</TableHead>
                      <TableHead>Checkpoint</TableHead>
                      <TableHead>Step</TableHead>
                      <TableHead>Val loss</TableHead>
                      <TableHead>Perplexite</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {comparison.map((entry) => (
                      <TableRow key={entry.checkpointId}>
                        <TableCell className="font-mono">#{entry.rank}</TableCell>
                        <TableCell className="font-mono">
                          {entry.checkpointId}
                          {entry.isBest && (
                            <Badge variant="warning" size="sm">
                              Best
                            </Badge>
                          )}
                        </TableCell>
                        <TableCell className="font-mono">
                          {formatNumber(entry.step)}
                        </TableCell>
                        <TableCell className="font-mono">
                          {entry.valLoss !== null ? entry.valLoss.toFixed(4) : '-'}
                        </TableCell>
                        <TableCell className="font-mono">
                          {entry.perplexity !== null ? entry.perplexity.toFixed(2) : '-'}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </Box>
            </Box>
          )}
        </Stack>
      )}
    </ContentCard>
  )
}
