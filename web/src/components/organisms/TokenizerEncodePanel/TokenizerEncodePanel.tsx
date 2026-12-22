import type React from 'react'
import { Stack } from '@/components/atoms/Stack'
import { Flex } from '@/components/atoms/Flex'
import { Text } from '@/components/atoms/Text'
import { Heading } from '@/components/atoms/Heading'
import { Divider } from '@/components/atoms/Divider'
import { Button } from '@/components/atoms/Button'
import { Icon } from '@/components/atoms/Icon'
import { Alert } from '@/components/molecules/Alert'
import { ContentCard } from '@/components/molecules/ContentCard'
import { ToggleGroup, type ToggleOption } from '@/components/molecules/ToggleGroup'
import { TextField } from '@/components/molecules/TextField'
import { formatNumber } from '@/utils/format'
import type { TokenizerCorpusSource } from '@/types/tokenizer'

const SOURCE_OPTIONS: ToggleOption[] = [
  { value: 'corpus', label: 'Corpus nettoye' },
  { value: 'malagasy', label: 'Malagasy (data.jsonl)' },
]

export interface TokenizerEncodePanelProps {
  source?: TokenizerCorpusSource
  onSourceChange?: (source: TokenizerCorpusSource) => void
  shardSizeTokens: number
  onShardSizeTokensChange: (value: number) => void
  languages: string[]
  onLanguagesChange: (languages: string[]) => void
  availableLanguages: string[]
  hasTokenizer: boolean
  onEncode: () => void
  isStarting: boolean
  isDisabled?: boolean
  className?: string
}

export const TokenizerEncodePanel: React.FC<TokenizerEncodePanelProps> = ({
  source = 'corpus',
  onSourceChange,
  shardSizeTokens,
  onShardSizeTokensChange,
  languages,
  onLanguagesChange,
  availableLanguages,
  hasTokenizer,
  onEncode,
  isStarting,
  isDisabled = false,
  className,
}) => {
  const languageOptions: ToggleOption[] = (
    availableLanguages.length > 0 ? availableLanguages : ['fr', 'en']
  ).map((language) => ({ value: language, label: language.toUpperCase() }))

  const handleShardSizeChange = (raw: string) => {
    const parsed = Number.parseInt(raw, 10)
    if (Number.isNaN(parsed)) return
    onShardSizeTokensChange(Math.min(100_000_000, Math.max(1_000, parsed)))
  }

  const isMalagasy = source === 'malagasy'

  const handleSourceChange = (values: string[]) => {
    const next = values[0]
    if (next === 'corpus' || next === 'malagasy') {
      onSourceChange?.(next)
    }
  }

  return (
    <ContentCard className={['p-6', className].filter(Boolean).join(' ')}>
      <Stack spacing="md">
        <Stack spacing="sm">
          <Heading level={2} size="lg" weight="semibold" color="default">
            Encoder le corpus
          </Heading>
          <Text size="sm" color="muted">
            Transformez chaque document en identifiants et ecrivez des shards binaires.
          </Text>
        </Stack>

        <Divider className="mb-2" />

        <Stack spacing="sm">
          <Text size="sm" weight="semibold" color="default">
            Source du corpus
          </Text>
          <ToggleGroup
            options={SOURCE_OPTIONS}
            value={[source]}
            onChange={handleSourceChange}
            isDisabled={isDisabled}
          />
          <Text size="xs" color="muted">
            {isMalagasy
              ? 'Le corpus malagasy (data/corpus/data.jsonl) est encode en shards MG.'
              : 'Le corpus nettoye est filtre par les langues selectionnees.'}
          </Text>
        </Stack>

        {!hasTokenizer && (
          <Alert
            variant="warning"
            title="Tokenizer requis"
            message="Entrainez un tokenizer avant de lancer l'encodage du corpus."
          />
        )}

        <TextField
          label="Taille des shards (tokens)"
          helperText={formatNumber(shardSizeTokens)}
          type="number"
          value={shardSizeTokens}
          min={1000}
          max={100000000}
          step={100000}
          disabled={isDisabled}
          onChange={(event) => handleShardSizeChange(event.currentTarget.value)}
        />

        {!isMalagasy && (
          <Stack spacing="sm">
            <Flex align="center" justify="between">
              <Text size="sm" weight="semibold" color="default">
                Langues a encoder
              </Text>
              <Text size="xs" color="muted">
                {languages.length === 0 ? 'Toutes les langues' : `${languages.length} selectionnee(s)`}
              </Text>
            </Flex>
            <ToggleGroup
              options={languageOptions}
              value={languages}
              onChange={onLanguagesChange}
              multiple
              isDisabled={isDisabled}
            />
            <Text size="xs" color="muted">
              Laissez vide pour encoder l'integralite du corpus.
            </Text>
          </Stack>
        )}

        <Flex align="center" justify="end" className="pt-2">
          <Button
            variant="primary"
            size="lg"
            isLoading={isStarting}
            onClick={onEncode}
            disabled={isDisabled || isStarting || !hasTokenizer}
            leftIcon={!isStarting && <Icon name="download-icon" size="md" aria-hidden />}
          >
            {isStarting ? 'Encodage en cours...' : 'Encoder le corpus'}
          </Button>
        </Flex>
      </Stack>
    </ContentCard>
  )
}
