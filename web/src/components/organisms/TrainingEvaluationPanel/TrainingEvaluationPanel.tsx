import type React from 'react'
import { Box } from '@/components/atoms/Box'
import { Stack } from '@/components/atoms/Stack'
import { Flex } from '@/components/atoms/Flex'
import { Text } from '@/components/atoms/Text'
import { Button } from '@/components/atoms/Button'
import { Icon } from '@/components/atoms/Icon'
import { Badge } from '@/components/atoms/Badge'
import { ContentCard } from '@/components/molecules/ContentCard'
import { EmptyState } from '@/components/molecules/EmptyState'
import { TextField } from '@/components/molecules/TextField'
import { formatNumber } from '@/utils/format'
import type { GenerationOutput } from '@/types/training'

const DEFAULT_SUGGESTIONS = [
  "Qui est Jesus-Christ ?",
  "Que raconte le livre de la Genese ?",
  "Resume la vie de Jesus selon les visions de Maria Valtorta.",
  "Que sais-tu sur Madagascar ?",
  "Inona ny vaovao momba an'i Madagasikara ?",
  "Miteny malagasy ve ianao ?",
]

export interface TrainingEvaluationPanelProps {
  hasActiveJob: boolean
  prompt: string
  result: GenerationOutput | null
  isEvaluating?: boolean
  suggestions?: string[]
  onPromptChange: (value: string) => void
  onEvaluate: () => void
  onSuggestionSelect: (value: string) => void
  className?: string
}

/**
 * Organisme TrainingEvaluationPanel : generation de texte depuis le
 * checkpoint du job actif pour evaluer qualitativement le modele.
 */
export const TrainingEvaluationPanel: React.FC<TrainingEvaluationPanelProps> = ({
  hasActiveJob,
  prompt,
  result,
  isEvaluating = false,
  suggestions = DEFAULT_SUGGESTIONS,
  onPromptChange,
  onEvaluate,
  onSuggestionSelect,
  className,
}) => (
  <ContentCard
    title="Evaluation du modele"
    description="Genere une reponse a partir du checkpoint du job selectionne"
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
            onClick={onEvaluate}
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
      </Stack>
    )}
  </ContentCard>
)
