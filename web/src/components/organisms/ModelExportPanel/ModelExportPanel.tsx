import type React from 'react'
import { Box } from '@/components/atoms/Box'
import { Stack } from '@/components/atoms/Stack'
import { Flex } from '@/components/atoms/Flex'
import { Text } from '@/components/atoms/Text'
import { Button } from '@/components/atoms/Button'
import { Icon } from '@/components/atoms/Icon'
import { Badge } from '@/components/atoms/Badge'
import { Alert } from '@/components/molecules/Alert'
import { ContentCard } from '@/components/molecules/ContentCard'
import { EmptyState } from '@/components/molecules/EmptyState'
import { MetaItem } from '@/components/molecules/MetaItem'
import { SelectField } from '@/components/molecules/SelectField'
import { TextField } from '@/components/molecules/TextField'
import { formatDate, formatNumber } from '@/utils/format'
import type { CheckpointInfo } from '@/types/training'
import type { ModelExportRecord, ModelImportResult } from '@/types/evaluation'

export interface ModelExportPanelProps {
  checkpoints: CheckpointInfo[]
  exports: ModelExportRecord[]
  selectedCheckpointId?: string
  outputName?: string
  maxTokens?: number
  isExporting?: boolean
  isLoading?: boolean
  isImporting?: boolean
  error?: string | null
  lastExport?: ModelExportRecord | null
  lastImport?: ModelImportResult | null
  allowImport?: boolean
  importModelName?: string
  onCheckpointChange?: (checkpointId: string) => void
  onOutputNameChange?: (value: string) => void
  onMaxTokensChange?: (value: number) => void
  onExport?: () => void
  onRefresh?: () => void
  onImportModelNameChange?: (value: string) => void
  onImport?: () => void
  onDismissError?: () => void
  className?: string
}

/**
 * Organisme ModelExportPanel : export d'un checkpoint au format Hugging Face
 * (GPT-2 compatible), liste des exports existants et import optionnel de poids.
 */
export const ModelExportPanel: React.FC<ModelExportPanelProps> = ({
  checkpoints,
  exports,
  selectedCheckpointId = '',
  outputName = '',
  maxTokens = 256,
  isExporting = false,
  isLoading = false,
  isImporting = false,
  error = null,
  lastExport = null,
  lastImport = null,
  allowImport = false,
  importModelName = '',
  onCheckpointChange,
  onOutputNameChange,
  onMaxTokensChange,
  onExport,
  onRefresh,
  onImportModelNameChange,
  onImport,
  onDismissError,
  className,
}) => {
  const checkpointOptions = checkpoints.map((checkpoint) => ({
    value: checkpoint.id,
    label: `${checkpoint.isBest ? '★ ' : ''}${checkpoint.modelName ?? 'Model'} - step ${formatNumber(checkpoint.step)} (${checkpoint.id})`,
  }))
  const selectedExists = checkpointOptions.some(
    (option) => option.value === selectedCheckpointId,
  )
  const effectiveSelection = selectedExists
    ? selectedCheckpointId
    : (checkpointOptions[0]?.value ?? '')
  const isExportDisabled = checkpoints.length === 0 || isExporting

  return (
    <ContentCard
      title="Export Hugging Face"
      description="Exportez un checkpoint compatible GPT-2 (config.json, poids, tokenizer, generation_config.json)"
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
      <Stack spacing="lg">
        {error && (
          <Alert
            variant="error"
            title="Erreur d'export"
            message={error}
            onDismiss={onDismissError}
          />
        )}

        {checkpoints.length === 0 ? (
          <EmptyState
            icon="hard-drive-icon"
            title="Aucun checkpoint exportable"
            description="Entrainez un modele compatible GPT-2 (RoPE desactive, LayerNorm, GELU) pour l'exporter."
          />
        ) : (
          <Stack spacing="lg">
            <Flex wrap gap="lg">
              <SelectField
                label="Checkpoint a exporter"
                options={checkpointOptions}
                value={effectiveSelection}
                onChange={(event) => onCheckpointChange?.(event.target.value)}
                containerClassName="flex-1 min-w-[280px]"
              />
              <TextField
                label="Nom du dossier d'export"
                value={outputName}
                onChange={(event) => onOutputNameChange?.(event.target.value)}
                placeholder="Automatique (slug du checkpoint)"
                helperText="Laissez vide pour generer un nom automatique."
                containerClassName="flex-1 min-w-[240px]"
              />
              <TextField
                label="Max tokens (generation)"
                type="number"
                value={maxTokens}
                onChange={(event) =>
                  onMaxTokensChange?.(parseInt(event.target.value, 10) || 0)
                }
                min={1}
                max={4096}
                containerClassName="w-full max-w-[180px]"
              />
            </Flex>
            <Flex align="center" gap="md" wrap>
              <Button
                variant="primary"
                size="md"
                leftIcon={<Icon name="download-icon" size="sm" aria-hidden />}
                onClick={onExport}
                disabled={isExportDisabled}
                isLoading={isExporting}
              >
                {isExporting ? 'Export en cours...' : 'Exporter au format Hugging Face'}
              </Button>
              {isExporting && (
                <Badge variant="warning" size="md" dot>
                  Conversion des poids...
                </Badge>
              )}
            </Flex>
          </Stack>
        )}

        {lastExport && (
          <Box className="rounded-lg border border-green-500 bg-green-100/50 p-4">
            <Stack spacing="sm">
              <Flex align="center" gap="sm" wrap>
                <Icon name="check-circle-icon" size="sm" color="success" aria-hidden />
                <Text size="sm" weight="semibold" color="success">
                  Export termine
                </Text>
                <Badge variant="success" size="sm">
                  {lastExport.exportId}
                </Badge>
              </Flex>
              <MetaItem
                icon="hard-drive-icon"
                label="Dossier"
                value={lastExport.path}
                mono
              />
              <MetaItem
                icon="file-text-icon"
                label="Fichiers"
                value={lastExport.files.join(', ')}
                mono
              />
            </Stack>
          </Box>
        )}

        {allowImport && (
          <Box className="border-t border-border pt-4">
            <Stack spacing="md">
              <Text size="sm" weight="semibold" color="muted">
                Importer des poids GPT-2 pre-entraines (optionnel, necessite transformers)
              </Text>
              <Flex wrap gap="lg" align="end">
                <TextField
                  label="Modele Hugging Face"
                  value={importModelName}
                  onChange={(event) => onImportModelNameChange?.(event.target.value)}
                  placeholder="gpt2 ou chemin local"
                  containerClassName="flex-1 min-w-[240px]"
                />
                <Button
                  variant="outline"
                  size="md"
                  leftIcon={<Icon name="download-icon" size="sm" aria-hidden />}
                  onClick={onImport}
                  disabled={isImporting || importModelName.trim().length === 0}
                  isLoading={isImporting}
                >
                  {isImporting ? 'Import...' : 'Importer les poids'}
                </Button>
              </Flex>
              {lastImport && (
                <Alert
                  variant="success"
                  title="Poids importes"
                  message={`Checkpoint cree: ${lastImport.id}`}
                />
              )}
            </Stack>
          </Box>
        )}

        <Box className="border-t border-border pt-4">
          <Text size="sm" weight="semibold" color="muted" className="mb-2">
            Exports existants ({exports.length})
          </Text>
          {isLoading ? (
            <Flex align="center" gap="sm">
              <Icon name="loader-icon" size="sm" color="muted" aria-hidden />
              <Text size="sm" color="muted">
                Chargement des exports...
              </Text>
            </Flex>
          ) : exports.length === 0 ? (
            <EmptyState
              icon="download-icon"
              title="Aucun export"
              description="Les dossiers Hugging Face exportes apparaitront ici."
            />
          ) : (
            <Box className="divide-y divide-border rounded-lg border border-border">
              {exports.map((record) => (
                <Box key={record.exportId} className="p-4">
                  <Flex align="center" justify="between" gap="md" wrap>
                    <Stack spacing="xs" className="min-w-0">
                      <Flex align="center" gap="sm" wrap>
                        <Text size="md" weight="semibold" color="default" className="truncate">
                          {record.modelName ?? record.checkpointId}
                        </Text>
                        <Badge variant="default" size="sm">
                          {record.exportId}
                        </Badge>
                      </Flex>
                      <Text size="xs" color="muted" className="font-mono break-all">
                        {record.path}
                      </Text>
                      <Flex align="center" gap="md" wrap>
                        <MetaItem
                          icon="hard-drive-icon"
                          value={record.checkpointId}
                          mono
                        />
                        <MetaItem
                          icon="calendar-icon"
                          value={formatDate(record.createdAt)}
                        />
                        <MetaItem
                          icon="file-text-icon"
                          value={`${record.files.length} fichier(s)`}
                        />
                      </Flex>
                    </Stack>
                  </Flex>
                </Box>
              ))}
            </Box>
          )}
        </Box>
      </Stack>
    </ContentCard>
  )
}
