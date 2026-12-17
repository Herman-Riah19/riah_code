/**
 * Evaluation and Hugging Face interoperability API contracts.
 */

import type { CheckpointInfo } from '@/types/training'

export type EvaluationMode = 'qualitative' | 'quantitative' | 'prompts'

export type FinishReason = 'eos' | 'maxTokens' | 'stop'

/** Payload for quantitative validation loss/perplexity evaluation. */
export interface EvaluateJobPayload {
  checkpointId?: string
  evalSteps: number
  batchSize: number
  stride?: number | null
}

/** Payload for the combined job evaluation route (qualitative or quantitative). */
export interface CombinedEvaluationPayload extends EvaluateJobPayload {
  prompt?: string
  maxTokens?: number
  temperature?: number
  topK?: number | null
  topP?: number
  repetitionPenalty?: number
  stopSequences?: string[]
  seed?: number | null
}

/** One generated answer from a benchmark prompt suite. */
export interface PromptResult {
  prompt: string
  completion: string
  finishReason: FinishReason
  generatedTokens: number
}

/** Persisted evaluation report returned by the API. */
export interface EvaluationReport {
  evaluationId: string
  checkpointId: string
  jobId: string | null
  modelName: string | null
  evalLoss: number | null
  perplexity: number | null
  tokensEvaluated: number
  durationSeconds: number
  evalSteps: number
  batchSize: number
  stride: number | null
  promptResults: PromptResult[]
  createdAt: string
}

/** Payload for the benchmark prompt suite endpoint. */
export interface PromptSuitePayload {
  checkpointId?: string
  prompts: string[]
  maxTokens: number
  temperature: number
  topK?: number | null
  topP: number
  repetitionPenalty: number
  stopSequences?: string[]
  seed?: number | null
}

/** Ranked checkpoint comparison entry derived from checkpoint metadata. */
export interface CheckpointComparisonEntry {
  rank: number
  checkpointId: string
  modelName: string | null
  step: number
  valLoss: number | null
  perplexity: number | null
  isBest: boolean
}

/** Payload to export a Riah checkpoint to Hugging Face format. */
export interface ModelExportPayload {
  checkpointId: string
  outputName?: string
  maxTokens?: number
  temperature?: number
  topK?: number | null
  topP?: number
  repetitionPenalty?: number
}

/** Description of one persisted Hugging Face export folder. */
export interface ModelExportRecord {
  exportId: string
  checkpointId: string
  modelName: string | null
  path: string
  files: string[]
  createdAt: string
}

/** Payload to import pretrained GPT-2 weights. */
export interface ModelImportPayload {
  modelName: string
  checkpointId?: string
}

/** Result returned after a successful GPT-2 import. */
export type ModelImportResult = CheckpointInfo
