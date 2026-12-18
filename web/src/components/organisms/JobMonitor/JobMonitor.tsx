import type React from 'react'
import { Box } from '@/components/atoms/Box'
import { Stack } from '@/components/atoms/Stack'
import { Flex } from '@/components/atoms/Flex'
import { Text } from '@/components/atoms/Text'
import { Heading } from '@/components/atoms/Heading'
import { Divider } from '@/components/atoms/Divider'
import { Button } from '@/components/atoms/Button'
import { Icon } from '@/components/atoms/Icon'
import { ContentCard } from '@/components/molecules/ContentCard'
import { StatGrid } from '@/components/molecules/StatGrid'
import { MetaItem } from '@/components/molecules/MetaItem'
import { Alert } from '@/components/molecules/Alert'
import { JobStatusBadge } from '@/components/molecules/JobStatusBadge'
import { JobStatusIcon } from '@/components/molecules/JobStatusIcon'
import { formatDate, formatNumber } from '@/utils/format'
import { getJobStatusPresentation } from '@/utils/jobStatus'
import type { JobConfigField, MonitorableJob } from '@/types/job'

export interface JobMonitorProps {
  job: MonitorableJob | null
  /** Human readable job name displayed in the header. */
  title?: string
  /** Maps progress keys to localized labels. Unknown keys fall back to the raw key. */
  progressLabels?: Record<string, string>
  /** Ordered configuration entries rendered below the header. */
  configFields?: JobConfigField[]
  onResume?: () => void
  onDismiss?: () => void
  /** Rend le contenu sans carte parente (pour composition dans un autre panneau). */
  embedded?: boolean
  className?: string
}

function hasValue(value: unknown): boolean {
  if (value === null || value === undefined) return false
  if (Array.isArray(value)) return value.length > 0
  if (typeof value === 'string') return value.length > 0
  return true
}

function formatConfigValue(value: unknown): string {
  if (Array.isArray(value)) return value.map((item) => String(item)).join(', ')
  if (typeof value === 'number') return formatNumber(value)
  if (typeof value === 'boolean') return value ? 'oui' : 'non'
  if (value === null || value === undefined) return '-'
  return String(value)
}

export const JobMonitor: React.FC<JobMonitorProps> = ({
  job,
  title = 'Job',
  progressLabels = {},
  configFields = [],
  onResume,
  onDismiss,
  embedded = false,
  className,
}) => {
  if (!job) return null

  const presentation = getJobStatusPresentation(job.status)
  const isActive = presentation.isActive
  const visibleConfigFields = configFields.filter((field) => hasValue(job.config[field.key]))
  const numericProgress = Object.entries(job.progress).filter(
    ([, value]) => typeof value === 'number',
  )

  const content = (
    <Stack spacing="md">
      <Flex align="start" justify="between" gap="md" className="mb-4">
        <Flex align="center" gap="sm" className="flex-1 min-w-0">
          <JobStatusIcon status={job.status} size="md" />
          <Stack spacing="xs" className="min-w-0">
            <Flex align="center" gap="sm">
              <Heading level={3} size="md" weight="semibold" color="default" className="truncate">
                {title}
              </Heading>
              <JobStatusBadge status={job.status} />
            </Flex>
            <Text size="sm" color="muted" className="font-mono truncate">
              {job.id}
            </Text>
          </Stack>
        </Flex>

        <Flex align="center" gap="sm">
          {presentation.isTerminal && onDismiss && (
            <Button variant="ghost" size="sm" onClick={onDismiss} aria-label="Fermer">
              <Icon name="x-icon" size="sm" aria-hidden />
            </Button>
          )}
          {job.status === 'failed' && onResume && (
            <Button
              variant="outline"
              size="sm"
              onClick={onResume}
              leftIcon={<Icon name="rotate-cw-icon" size="sm" aria-hidden />}
            >
              Reprendre
            </Button>
          )}
        </Flex>
      </Flex>

      <Divider />

      {visibleConfigFields.length > 0 && (
        <Box className="rounded-lg bg-muted/50 p-3">
          <Text size="xs" weight="semibold" color="muted" className="mb-2 uppercase tracking-wide">
            Configuration
          </Text>
          <Flex wrap gap="md">
            {visibleConfigFields.map((field) => (
              <MetaItem
                key={field.key}
                icon={field.icon}
                label={field.label}
                value={formatConfigValue(job.config[field.key])}
              />
            ))}
          </Flex>
        </Box>
      )}

      {numericProgress.length > 0 && (
        <Stack spacing="sm">
          <Text size="xs" weight="semibold" color="muted" className="uppercase tracking-wide">
            Progression
          </Text>
          <StatGrid
            variant="tile"
            columns={4}
            items={numericProgress.map(([key, value]) => ({
              key,
              label: progressLabels[key] ?? key,
              value: formatNumber(value as number),
            }))}
          />
        </Stack>
      )}

      {job.status === 'failed' && job.error && (
        <Alert variant="error" title="Erreur" message={job.error} />
      )}

      <Flex wrap align="center" gap="md" className="pt-2">
        <MetaItem icon="calendar-icon" label="Cree le" value={formatDate(job.createdAt)} />
        {job.startedAt && (
          <MetaItem icon="play-icon" label="Debute le" value={formatDate(job.startedAt)} />
        )}
        {job.finishedAt && (
          <MetaItem icon="square-icon" label="Fin le" value={formatDate(job.finishedAt)} />
        )}
      </Flex>
    </Stack>
  )

  const rootClassName = ['p-6', className].filter(Boolean).join(' ')

  if (embedded) {
    return (
      <Box
        className={rootClassName}
        role="status"
        aria-live={isActive ? 'polite' : 'off'}
      >
        {content}
      </Box>
    )
  }

  return (
    <ContentCard
      className={rootClassName}
      role="status"
      aria-live={isActive ? 'polite' : 'off'}
    >
      {content}
    </ContentCard>
  )
}
