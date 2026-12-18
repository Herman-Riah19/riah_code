import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  AreaChart,
  Area,
  Cell,
} from 'recharts'
import { Box } from '@/components/atoms/Box'
import { Heading } from '@/components/atoms/Heading'
import { Text } from '@/components/atoms/Text'
import { Flex } from '@/components/atoms/Flex'
import { Badge } from '@/components/atoms/Badge'
import { Divider } from '@/components/atoms/Divider'
import { Stack } from '@/components/atoms/Stack'
import { ProgressBar } from '@/components/atoms/ProgressBar'
import { ContentCard } from '@/components/molecules/ContentCard'
import { EmptyState } from '@/components/molecules/EmptyState'
import { formatNumber } from '@/utils/format'
import type { TrainingHistoryEntry, TrainingProgress } from '@/types/training'

interface MetricSeries {
  name: string
  data: Array<{ step: number; value: number }>
  color: string
}

export interface TrainingChartsProps {
  history: TrainingHistoryEntry[]
  currentProgress: TrainingProgress | null
  maxSteps: number
  /** Affiche l'etat du flux SSE dans l'en-tete. */
  isStreaming?: boolean
  /** Rend le contenu sans carte parente (pour composition dans un autre panneau). */
  embedded?: boolean
  className?: string
}

const LOSS_COLOR = '#ef4444'
const VAL_LOSS_COLOR = '#3b82f6'
const LR_COLOR = '#8b5cf6'
const THROUGHPUT_COLOR = '#22c55e'

function toSeries(history: TrainingHistoryEntry[], key: string, color: string): MetricSeries {
  const data = history
    .filter((entry) => entry[key] !== undefined)
    .map((entry) => ({
      step: entry.step,
      value: Number(entry[key]),
    }))
  return { name: key, data, color }
}

export function TrainingCharts({
  history,
  currentProgress,
  maxSteps,
  isStreaming,
  embedded = false,
  className,
}: TrainingChartsProps) {
  const lossSeries = toSeries(history, 'train/loss', LOSS_COLOR)
  const valLossSeries = toSeries(history, 'val/valLoss', VAL_LOSS_COLOR)
  const lrSeries = toSeries(history, 'learningRate', LR_COLOR)
  const throughputSeries = toSeries(history, 'tokensPerSecond', THROUGHPUT_COLOR)

  const hasLossData = lossSeries.data.length > 0
  const hasValLossData = valLossSeries.data.length > 0
  const hasLrData = lrSeries.data.length > 0
  const hasThroughputData = throughputSeries.data.length > 0

  const currentStep = currentProgress?.step ?? 0
  const currentLoss = currentProgress?.loss ?? null
  const currentValLoss = currentProgress?.bestValLoss ?? null
  const currentLr = currentProgress?.learningRate ?? null

  const progressPercent = maxSteps > 0 ? Math.min(100, (currentStep / maxSteps) * 100) : 0

  const content = (
    <>
      <Flex align="start" justify="between" gap="md" className="mb-6">
        <Stack spacing="xs">
          <Heading level={2} size="lg" weight="semibold">
            Metriques d'entrainement
          </Heading>
          <Text size="sm" color="muted">
            Historique complet + position actuelle (step {formatNumber(currentStep)} / {formatNumber(maxSteps)})
          </Text>
        </Stack>
        <Flex align="center" gap="sm" wrap>
          {isStreaming !== undefined && (
            <Badge variant={isStreaming ? 'success' : 'muted'} size="sm" dot>
              {isStreaming ? 'Flux direct actif' : 'Polling seulement'}
            </Badge>
          )}
          <Badge variant="accent" size="sm" dot>
            {progressPercent.toFixed(1)}%
          </Badge>
          <Text size="sm" color="muted" className="font-mono">
            {formatNumber(currentStep)} / {formatNumber(maxSteps)}
          </Text>
        </Flex>
      </Flex>

      <ProgressBar
        value={currentStep}
        max={maxSteps}
        size="sm"
        label="Progression de l'entrainement"
        className="mb-4"
      />

      <Divider className="mb-6" />

      <Stack spacing="lg">
        <Box className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          {/* Loss Chart */}
          {(hasLossData || hasValLossData) && (
          <Box className="min-w-0">
            <Flex align="center" justify="between" gap="md" className="mb-3">
              <Heading level={3} size="md" weight="semibold">
                Loss (entrainement & validation)
              </Heading>
              <Flex align="center" gap="md" className="text-xs">
                <Badge variant="success" size="sm" dot>
                  Train
                </Badge>
                {hasValLossData && <Badge variant="default" size="sm" dot>Val</Badge>}
                <Text color="muted">
                  Step actuel: {currentLoss !== null ? currentLoss.toFixed(4) : 'N/A'}
                  {currentValLoss !== null ? ` | Best Val: ${currentValLoss.toFixed(4)}` : ''}
                </Text>
              </Flex>
            </Flex>
            <Box className="relative h-[280px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={lossSeries.data}
                  margin={{ top: 10, right: 30, left: 20, bottom: 20 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                  <XAxis
                    dataKey="step"
                    type="number"
                    tick={{ fontSize: 11, fill: '#9ca3af' }}
                    tickFormatter={formatNumber}
                    axisLine={{ stroke: '#e5e7eb' }}
                    tickLine={false}
                  />
                  <YAxis
                    type="number"
                    tick={{ fontSize: 11, fill: '#9ca3af' }}
                    tickFormatter={(v) => v.toFixed(2)}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    formatter={(value) => [formatNumber(value as number), '']}
                    labelFormatter={(step) => `Step ${formatNumber(step as number)}`}
                    contentStyle={{
                      backgroundColor: '#fff',
                      border: '1px solid #e5e7eb',
                      borderRadius: '8px',
                      boxShadow: '0 4px 6px -1px rgba(0,0,0,0.1)',
                    }}
                  />
                  <Legend
                    wrapperStyle={{ paddingTop: '20px' }}
                    formatter={(value) => (
                      <Text size="xs" color="default">
                        {value}
                      </Text>
                    )}
                  />
                  <Line
                    type="monotone"
                    dataKey="value"
                    stroke={LOSS_COLOR}
                    strokeWidth={2}
                    dot={false}
                    activeDot={{ r: 6 }}
                    name="Train Loss"
                    connectNulls={true}
                  />
                  {hasValLossData && (
                    <Line
                      type="monotone"
                      dataKey="value"
                      data={valLossSeries.data}
                      stroke={VAL_LOSS_COLOR}
                      strokeWidth={2}
                      strokeDasharray="5 5"
                      dot={false}
                      activeDot={{ r: 6 }}
                      name="Val Loss"
                      connectNulls={true}
                    >
                      {valLossSeries.data.map((_, index) => (
                        <Cell key={index} fill={VAL_LOSS_COLOR} />
                      ))}
                    </Line>
                  )}
                </LineChart>
              </ResponsiveContainer>
            </Box>
          </Box>
        )}

        {/* Learning Rate Chart */}
        {hasLrData && (
          <Box className="min-w-0">
            <Flex align="center" justify="between" gap="md" className="mb-3">
              <Heading level={3} size="md" weight="semibold">
                Learning Rate Schedule
              </Heading>
              <Text size="xs" color="muted" className="font-mono">
                LR actuel: {currentLr !== null ? currentLr.toExponential(2) : 'N/A'}
              </Text>
            </Flex>
            <Box className="relative h-[280px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart
                  data={lrSeries.data}
                  margin={{ top: 10, right: 30, left: 20, bottom: 20 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                  <XAxis
                    dataKey="step"
                    type="number"
                    tick={{ fontSize: 11, fill: '#9ca3af' }}
                    tickFormatter={formatNumber}
                    axisLine={{ stroke: '#e5e7eb' }}
                    tickLine={false}
                  />
                  <YAxis
                    type="number"
                    tick={{ fontSize: 11, fill: '#9ca3af' }}
                    tickFormatter={(v) => (typeof v === 'number' ? v.toExponential(1) : '')}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    formatter={(value) => [
                      typeof value === 'number' ? value.toExponential(3) : String(value ?? ''),
                      'LR',
                    ]}
                    labelFormatter={(step) => `Step ${formatNumber(step as number)}`}
                    contentStyle={{
                      backgroundColor: '#fff',
                      border: '1px solid #e5e7eb',
                      borderRadius: '8px',
                      boxShadow: '0 4px 6px -1px rgba(0,0,0,0.1)',
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="value"
                    stroke={LR_COLOR}
                    fill={LR_COLOR}
                    fillOpacity={0.15}
                    strokeWidth={2}
                    connectNulls={true}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </Box>
          </Box>
        )}

        {/* Perplexity Chart (derived from loss) */}
        {(hasLossData || hasValLossData) && (
          <Box className="min-w-0">
            <Flex align="center" justify="between" gap="md" className="mb-3">
              <Heading level={3} size="md" weight="semibold">
                Perplexite (exp(Loss))
              </Heading>
              <Flex align="center" gap="md" className="text-xs">
                <Text color="muted" className="font-mono">
                  Ppl train: {currentLoss !== null ? Math.exp(currentLoss).toFixed(1) : 'N/A'}
                  {currentValLoss !== null ? ` | Ppl val: ${Math.exp(currentValLoss).toFixed(1)}` : ''}
                </Text>
              </Flex>
            </Flex>
            <Box className="relative h-[280px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={lossSeries.data.map((d) => ({ step: d.step, value: Math.exp(d.value) }))}
                  margin={{ top: 10, right: 30, left: 20, bottom: 20 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                  <XAxis
                    dataKey="step"
                    type="number"
                    tick={{ fontSize: 11, fill: '#9ca3af' }}
                    tickFormatter={formatNumber}
                    axisLine={{ stroke: '#e5e7eb' }}
                    tickLine={false}
                  />
                  <YAxis
                    type="number"
                    tick={{ fontSize: 11, fill: '#9ca3af' }}
                    tickFormatter={(v) => formatNumber(v)}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    formatter={(value) => [formatNumber(Number(value)), 'Perplexite']}
                    labelFormatter={(step) => `Step ${formatNumber(step as number)}`}
                    contentStyle={{
                      backgroundColor: '#fff',
                      border: '1px solid #e5e7eb',
                      borderRadius: '8px',
                      boxShadow: '0 4px 6px -1px rgba(0,0,0,0.1)',
                    }}
                  />
                  <Line
                    type="monotone"
                    dataKey="value"
                    stroke={LOSS_COLOR}
                    strokeWidth={2}
                    dot={false}
                    connectNulls={true}
                    name="Train Perplexite"
                  />
                  {hasValLossData && (
                    <Line
                      type="monotone"
                      dataKey="value"
                      stroke={VAL_LOSS_COLOR}
                      strokeWidth={2}
                      strokeDasharray="5 5"
                      dot={false}
                      data={valLossSeries.data.map((d) => ({ step: d.step, value: Math.exp(d.value) }))}
                      connectNulls={true}
                      name="Val Perplexite"
                    >
                      {valLossSeries.data.map((_, index) => (
                        <Cell key={index} fill={VAL_LOSS_COLOR} />
                      ))}
                    </Line>
                  )}
                </LineChart>
              </ResponsiveContainer>
            </Box>
          </Box>
        )}

        {/* Throughput chart (real tokens/second logged by the training loop) */}
        {hasThroughputData && (
          <Box className="min-w-0">
            <Flex align="center" justify="between" gap="md" className="mb-3">
              <Heading level={3} size="md" weight="semibold">
                Debit (tokens par seconde)
              </Heading>
              <Flex align="center" gap="md" className="text-xs">
                <Text size="xs" color="muted" className="font-mono">
                  Actuel: {formatNumber(Math.round(currentProgress?.tokensPerSecond ?? 0))} tok/s
                </Text>
                <Text size="xs" color="muted" className="font-mono">
                  Total: {formatNumber(currentProgress?.tokensSeen ?? 0)} tokens
                </Text>
              </Flex>
            </Flex>
            <Box className="relative h-[280px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart
                  data={throughputSeries.data}
                  margin={{ top: 10, right: 30, left: 20, bottom: 20 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                  <XAxis
                    dataKey="step"
                    type="number"
                    tick={{ fontSize: 11, fill: '#9ca3af' }}
                    tickFormatter={formatNumber}
                    axisLine={{ stroke: '#e5e7eb' }}
                    tickLine={false}
                  />
                  <YAxis
                    type="number"
                    tick={{ fontSize: 11, fill: '#9ca3af' }}
                    tickFormatter={(v) => formatNumber(v)}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    formatter={(value) => [
                      `${formatNumber(Math.round(Number(value)))} tok/s`,
                      'Debit',
                    ]}
                    labelFormatter={(step) => `Step ${formatNumber(step as number)}`}
                    contentStyle={{
                      backgroundColor: '#fff',
                      border: '1px solid #e5e7eb',
                      borderRadius: '8px',
                      boxShadow: '0 4px 6px -1px rgba(0,0,0,0.1)',
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="value"
                    stroke={THROUGHPUT_COLOR}
                    fill={THROUGHPUT_COLOR}
                    fillOpacity={0.15}
                    strokeWidth={2}
                    connectNulls={true}
                    name="Tokens/s"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </Box>
          </Box>
        )}

        </Box>

        {/* Empty state */}
        {!hasLossData && !hasValLossData && !hasLrData && !hasThroughputData && (
          <EmptyState
            icon="bar-chart-icon"
            title="Aucune metrique disponible"
            description="Les graphiques apparaitront apres les premieres iterations d'entrainement."
          />
        )}
      </Stack>
    </>
  )

  const rootClassName = ['p-6', className].filter(Boolean).join(' ')

  if (embedded) {
    return <Box className={rootClassName}>{content}</Box>
  }

  return <ContentCard className={rootClassName}>{content}</ContentCard>
}