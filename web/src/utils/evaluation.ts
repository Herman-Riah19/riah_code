import type { CheckpointComparisonEntry } from '@/types/evaluation'
import type { CheckpointInfo } from '@/types/training'

/** Rank checkpoints by validation loss (unknown last) without mutating the input. */
export function compareCheckpoints(checkpoints: CheckpointInfo[]): CheckpointComparisonEntry[] {
  return [...checkpoints]
    .sort((left, right) => {
      const leftKnown = left.valLoss !== null
      const rightKnown = right.valLoss !== null
      if (leftKnown !== rightKnown) return leftKnown ? -1 : 1
      if (!leftKnown || !rightKnown) return 0
      return (left.valLoss ?? 0) - (right.valLoss ?? 0)
    })
    .map((checkpoint, index) => ({
      rank: index + 1,
      checkpointId: checkpoint.id,
      modelName: checkpoint.modelName,
      step: checkpoint.step,
      valLoss: checkpoint.valLoss,
      perplexity:
        checkpoint.valLoss !== null && checkpoint.valLoss >= 0
          ? Math.exp(Math.min(checkpoint.valLoss, 700))
          : null,
      isBest: checkpoint.isBest,
    }))
}

/** Split a textarea of prompts (one per line) into trimmed non-empty prompts. */
export function parsePromptLines(value: string): string[] {
  return value
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => line.length > 0)
}
