/**
 * Evaluation and Hugging Face export/import API client.
 */

import type {
  CombinedEvaluationPayload,
  EvaluateJobPayload,
  EvaluationReport,
  ModelExportPayload,
  ModelExportRecord,
  ModelImportPayload,
  ModelImportResult,
  PromptSuitePayload,
} from '@/types/evaluation'
import { request } from '@/utils/request-api'

export const modelExportApi = {
  /** List persisted evaluations of a training job. */
  async listJobEvaluations(jobId: string): Promise<EvaluationReport[]> {
    const payload = await request<{ evaluations: EvaluationReport[] }>(
      `/api/training/jobs/${encodeURIComponent(jobId)}/evaluations`,
    )
    return payload.evaluations
  },

  /** Run a quantitative loss/perplexity evaluation on a job checkpoint. */
  async evaluateJob(
    jobId: string,
    payload: EvaluateJobPayload,
  ): Promise<EvaluationReport> {
    return request<EvaluationReport>(
      `/api/training/jobs/${encodeURIComponent(jobId)}/evaluations`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    )
  },

  /** Run the combined job evaluation endpoint (qualitative with prompt, quantitative otherwise). */
  async evaluateJobWithInference(
    jobId: string,
    payload: CombinedEvaluationPayload,
  ): Promise<EvaluationReport | Record<string, unknown>> {
    return request<EvaluationReport | Record<string, unknown>>(
      `/api/training/jobs/${encodeURIComponent(jobId)}/evaluations`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    )
  },

  /** Run a benchmark prompt suite on a checkpoint. */
  async runPromptSuite(payload: PromptSuitePayload): Promise<EvaluationReport> {
    return request<EvaluationReport>('/api/training/evaluations/prompts', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  /** Fetch one persisted evaluation report. */
  async getEvaluation(evaluationId: string): Promise<EvaluationReport> {
    return request<EvaluationReport>(
      `/api/training/evaluations/${encodeURIComponent(evaluationId)}`,
    )
  },

  /** Export a checkpoint to a Hugging Face folder. */
  async exportCheckpoint(payload: ModelExportPayload): Promise<ModelExportRecord> {
    return request<ModelExportRecord>('/api/models/export', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  /** List existing Hugging Face exports. */
  async listExports(): Promise<ModelExportRecord[]> {
    return request<ModelExportRecord[]>('/api/models/exports')
  },

  /** Import pretrained GPT-2 weights as a Riah checkpoint. */
  async importPretrainedWeights(payload: ModelImportPayload): Promise<ModelImportResult> {
    return request<ModelImportResult>('/api/models/import', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },
}
