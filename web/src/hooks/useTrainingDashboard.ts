import { useCallback, useEffect, useRef, useState } from 'react'
import { modelExportApi } from '@/services/modelExportApi'
import { trainingApi, createTrainingStream } from '@/services/trainingApi'
import { parsePromptLines } from '@/utils/evaluation'
import type { EvaluationMode, EvaluationReport } from '@/types/evaluation'
import type {
  CheckpointInfo,
  GenerationOutput,
  ModelPreset,
  SftDatasetInfo,
  TrainResumePayload,
  TrainStartPayload,
  TrainingDashboardState,
  TrainingHistoryEntry,
  TrainingJob,
  TrainingProgress,
  TrainingMode,
} from '@/types/training'

const POLL_INTERVAL_MS = 2000
const DEFAULT_PRESET = '125M'
const DEFAULT_BATCH_SIZE = 8
const DEFAULT_SEQ_LEN = 512
const DEFAULT_MAX_STEPS = 100_000
const DEFAULT_LR = 3e-4
const DEFAULT_WARMUP_STEPS = 2000
const DEFAULT_EVAL_INTERVAL = 1000
const DEFAULT_CHECKPOINT_INTERVAL = 5000
const DEFAULT_DTYPE = 'bf16' as const
const DEFAULT_DECAY_STEPS = 100_000
const DEFAULT_EVAL_STEPS = 100
const DEFAULT_EVALUATION_EVAL_STEPS = 50
const DEFAULT_EVALUATION_BATCH_SIZE = 8
const DEFAULT_EVALUATION_PROMPTS = [
  "Qui est Jesus-Christ ?",
  "Que raconte le livre de la Genese ?",
  "Que sais-tu sur Madagascar ?",
].join('\n')

function toMessage(cause: unknown): string {
  return cause instanceof Error ? cause.message : 'Erreur inattendue'
}

function isActiveJob(job: TrainingJob | null): boolean {
  return job?.status === 'pending' || job?.status === 'running'
}

function isActiveStatus(status: TrainingJob['status'] | null): boolean {
  return status === 'pending' || status === 'running'
}

function presetToConfig(preset: string): { batchSize: number; seqLen: number; maxSteps: number; dtype: 'fp32' | 'fp16' | 'bf16' } {
  switch (preset) {
    case 'tiny':
      return { batchSize: 16, seqLen: 128, maxSteps: 10_000, dtype: 'fp32' }
    case 'mini':
      return { batchSize: 8, seqLen: 512, maxSteps: 20_000, dtype: 'bf16' }
    case '125M':
      return { batchSize: 8, seqLen: 512, maxSteps: 100_000, dtype: 'bf16' }
    case '350M':
      return { batchSize: 4, seqLen: 1024, maxSteps: 200_000, dtype: 'bf16' }
    case '760M':
      return { batchSize: 2, seqLen: 2048, maxSteps: 500_000, dtype: 'bf16' }
    case '1.3B':
      return { batchSize: 1, seqLen: 2048, maxSteps: 1_000_000, dtype: 'bf16' }
    default:
      return { batchSize: DEFAULT_BATCH_SIZE, seqLen: DEFAULT_SEQ_LEN, maxSteps: DEFAULT_MAX_STEPS, dtype: DEFAULT_DTYPE }
  }
}

export function useTrainingDashboard() {
  const [jobs, setJobs] = useState<TrainingJob[]>([])
  const [activeJob, setActiveJob] = useState<TrainingJob | null>(null)
  const [history, setHistory] = useState<TrainingHistoryEntry[]>([])
  const [checkpoints, setCheckpoints] = useState<CheckpointInfo[]>([])
  const [presets, setPresets] = useState<ModelPreset[]>([])
  const [sftDatasets, setSftDatasets] = useState<SftDatasetInfo[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [isStreaming, setIsStreaming] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Form state
  const [preset, setPreset] = useState(DEFAULT_PRESET)
  const [modelName, setModelName] = useState('default')
  const [trainingMode, setTrainingMode] = useState<TrainingMode>('pretrain')
  const [sftDataset, setSftDataset] = useState('')
  const [valRatio, setValRatio] = useState(0.1)
  const [batchSize, setBatchSize] = useState(DEFAULT_BATCH_SIZE)
  const [seqLen, setSeqLen] = useState(DEFAULT_SEQ_LEN)
  const [stride, setStride] = useState(0)
  const [maxSteps, setMaxSteps] = useState(DEFAULT_MAX_STEPS)
  const [lr, setLr] = useState(DEFAULT_LR)
  const [warmupSteps, setWarmupSteps] = useState(DEFAULT_WARMUP_STEPS)
  const [evalInterval, setEvalInterval] = useState(DEFAULT_EVAL_INTERVAL)
  const [checkpointInterval, setCheckpointInterval] = useState(DEFAULT_CHECKPOINT_INTERVAL)
  const [dtype, setDtype] = useState<TrainingDashboardState['dtype']>(DEFAULT_DTYPE)

  // Evaluation
  const [evalPrompt, setEvalPrompt] = useState("Qu'est-ce que l'intelligence artificielle ?")
  const [evalResult, setEvalResult] = useState<GenerationOutput | null>(null)
  const [isEvaluating, setIsEvaluating] = useState(false)
  const [evaluationMode, setEvaluationMode] = useState<EvaluationMode>('qualitative')
  const [evaluationCheckpointId, setEvaluationCheckpointId] = useState('')
  const [evaluationEvalSteps, setEvaluationEvalSteps] = useState(DEFAULT_EVALUATION_EVAL_STEPS)
  const [evaluationBatchSize, setEvaluationBatchSize] = useState(DEFAULT_EVALUATION_BATCH_SIZE)
  const [evaluationStride, setEvaluationStride] = useState(0)
  const [evaluationReport, setEvaluationReport] = useState<EvaluationReport | null>(null)
  const [evaluationHistory, setEvaluationHistory] = useState<EvaluationReport[]>([])
  const [evaluationPromptsText, setEvaluationPromptsText] = useState(DEFAULT_EVALUATION_PROMPTS)
  const [evaluationError, setEvaluationError] = useState<string | null>(null)

  // SSE stream ref
  const streamRef = useRef<ReturnType<typeof createTrainingStream> | null>(null)
  const unsubscribeRef = useRef<(() => void) | null>(null)

  const clearError = useCallback(() => setError(null), [])
  const clearEvaluationError = useCallback(() => setEvaluationError(null), [])

  const setFormField = useCallback(<K extends keyof TrainingDashboardState>(key: K, value: TrainingDashboardState[K]) => {
    switch (key) {
      case 'preset': {
        const selectedPreset = value as string
        const config = presetToConfig(selectedPreset)
        setPreset(selectedPreset)
        setBatchSize(config.batchSize)
        setSeqLen(config.seqLen)
        setMaxSteps(config.maxSteps)
        setDtype(config.dtype)
        break
      }
      case 'modelName': setModelName(value as string); break
      case 'trainingMode': setTrainingMode(value as TrainingMode); break
      case 'sftDataset': setSftDataset(value as string); break
      case 'valRatio': setValRatio(value as number); break
      case 'batchSize': setBatchSize(value as number); break
      case 'seqLen': setSeqLen(value as number); break
      case 'stride': setStride(value as number); break
      case 'maxSteps': setMaxSteps(value as number); break
      case 'lr': setLr(value as number); break
      case 'warmupSteps': setWarmupSteps(value as number); break
      case 'evalInterval': setEvalInterval(value as number); break
      case 'checkpointInterval': setCheckpointInterval(value as number); break
      case 'dtype': setDtype(value as 'fp32' | 'fp16' | 'bf16'); break
      case 'evalPrompt': setEvalPrompt(value as string); break
      case 'evaluationMode': setEvaluationMode(value as EvaluationMode); break
      case 'evaluationCheckpointId': setEvaluationCheckpointId(value as string); break
      case 'evaluationEvalSteps': setEvaluationEvalSteps(value as number); break
      case 'evaluationBatchSize': setEvaluationBatchSize(value as number); break
      case 'evaluationStride': setEvaluationStride(value as number); break
      case 'evaluationPromptsText': setEvaluationPromptsText(value as string); break
      default:
        // For other fields, we'll handle them individually
        break
    }
  }, [])

  const loadPresets = useCallback(async () => {
    try {
      setPresets(await trainingApi.listPresets())
    } catch (cause) {
      setError(toMessage(cause))
    }
  }, [])

  const loadSftDatasets = useCallback(async () => {
    try {
      const datasets = await trainingApi.listSftDatasets()
      setSftDatasets(datasets)
      setSftDataset((previous) =>
        datasets.some((dataset) => dataset.name === previous)
          ? previous
          : datasets[0]?.name ?? '',
      )
    } catch (cause) {
      setError(toMessage(cause))
    }
  }, [])

  const loadJobs = useCallback(async () => {
    try {
      const jobsList = await trainingApi.listJobs()
      setJobs(jobsList)
      // Auto-select the first active job without replacing live SSE progress.
      const active = jobsList.find(isActiveJob)
      if (active) {
        setActiveJob((prev) => (prev && prev.id === active.id ? prev : active))
      }
    } catch (cause) {
      setError(toMessage(cause))
    }
  }, [])

  const loadCheckpoints = useCallback(async () => {
    try {
      const ckpts = await trainingApi.listCheckpoints()
      setCheckpoints(ckpts)
    } catch (cause) {
      setError(toMessage(cause))
    }
  }, [])

  const selectJob = useCallback((job: TrainingJob) => {
    setActiveJob(job)
    setEvalResult(null)
    setEvaluationError(null)
    setEvaluationReport(null)
    setEvaluationCheckpointId('')
  }, [])

  const loadEvaluations = useCallback(async (jobId: string) => {
    try {
      setEvaluationHistory(await modelExportApi.listJobEvaluations(jobId))
    } catch (cause) {
      setEvaluationError(toMessage(cause))
    }
  }, [])

  const dismissJob = useCallback(() => {
    setActiveJob(null)
    setHistory([])
    // Stop any active stream
    if (streamRef.current) {
      streamRef.current.stop()
      streamRef.current = null
    }
    if (unsubscribeRef.current) {
      unsubscribeRef.current()
      unsubscribeRef.current = null
    }
    setIsStreaming(false)
  }, [])

  const loadHistory = useCallback(async (jobId: string) => {
    try {
      const hist = await trainingApi.getHistory(jobId)
      setHistory(hist)
    } catch (cause) {
      setError(toMessage(cause))
    }
  }, [])

  // Selecting a job (including a finished one) must also load its metric history.
  const selectJobWithHistory = useCallback(
    (job: TrainingJob) => {
      selectJob(job)
      void loadHistory(job.id)
    },
    [loadHistory, selectJob],
  )

  const startStreaming = useCallback((jobId: string) => {
    if (streamRef.current) {
      streamRef.current.stop()
    }
    if (unsubscribeRef.current) {
      unsubscribeRef.current()
    }

    const stream = createTrainingStream(jobId)
    streamRef.current = stream

    unsubscribeRef.current = stream.subscribe((data) => {
      if (data && typeof data === 'object' && 'disconnected' in data) {
        setIsStreaming(false)
        return
      }
      setIsStreaming(true)
      // Update active job progress in real-time
      setActiveJob((prev) => {
        if (!prev || prev.id !== jobId) return prev
        return { ...prev, progress: data as TrainingProgress }
      })
      // Also update jobs list
      setJobs((prev) => prev.map((j) => (j.id === jobId ? { ...j, progress: data as TrainingJob['progress'] } : j)))
    })

    stream.start()
  }, [])

  const stopStreaming = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.stop()
      streamRef.current = null
    }
    if (unsubscribeRef.current) {
      unsubscribeRef.current()
      unsubscribeRef.current = null
    }
    setIsStreaming(false)
  }, [])

  // Keep the SSE stream and the polling fallback bound to the job identity,
  // not to the whole job object (which changes on every SSE frame).
  const activeJobId = activeJob?.id ?? null
  const activeJobStatus = activeJob?.status ?? null

  useEffect(() => {
    if (!activeJobId || !isActiveStatus(activeJobStatus)) {
      return
    }

    // Start SSE stream (live progress) plus a polling fallback (history + status).
    startStreaming(activeJobId)

    // Load the JSONL history right away so charts are not empty while training runs.
    // Deferred out of the effect body to avoid a cascading render.
    const initialHistoryTimer = window.setTimeout(() => {
      void loadHistory(activeJobId)
    }, 0)

    const interval = window.setInterval(() => {
      void (async () => {
        try {
          const nextJob = await trainingApi.getJob(activeJobId)
          setActiveJob(nextJob)
          setJobs((prev) => prev.map((j) => (j.id === nextJob.id ? nextJob : j)))
          // SSE only carries the snapshot: refresh the log-derived chart series.
          void loadHistory(activeJobId)
          if (
            nextJob.status === 'completed' ||
            nextJob.status === 'failed' ||
            nextJob.status === 'cancelled'
          ) {
            window.clearInterval(interval)
            stopStreaming()
            void loadJobs()
            void loadCheckpoints()
          }
        } catch (cause) {
          setError(toMessage(cause))
        }
      })()
    }, POLL_INTERVAL_MS)

    return () => {
      window.clearTimeout(initialHistoryTimer)
      window.clearInterval(interval)
      stopStreaming()
    }
  }, [
    activeJobId,
    activeJobStatus,
    loadHistory,
    loadJobs,
    loadCheckpoints,
    startStreaming,
    stopStreaming,
  ])

  const startTraining = useCallback(async () => {
    setIsSubmitting(true)
    setError(null)
    try {
      const payload: TrainStartPayload = {
        preset,
        modelName,
        trainingMode,
        sftDataset: trainingMode === 'sft' ? sftDataset : undefined,
        valRatio,
        batchSize,
        seqLen,
        stride: stride > 0 ? stride : undefined,
        maxSteps,
        lr,
        warmupSteps,
        evalInterval,
        checkpointInterval,
        dtype,
        numWorkers: 0,
        microBatchSize: undefined,
        trainShards: undefined,
        valShards: undefined,
        optimizer: 'adamw',
        minLr: lr * 0.1,
        weightDecay: 0.1,
        beta1: 0.9,
        beta2: 0.95,
        eps: 1e-8,
        gradClip: 1.0,
        scheduler: 'cosine_warmup',
        maxEpochs: undefined,
        gradientAccumulationSteps: 1,
        logInterval: 10,
        keepLastNCheckpoints: 3,
        saveOptimizer: true,
        saveRng: true,
        useGradScaler: true,
        compileModel: false,
        tensorboard: false,
        labelSmoothing: 0,
        seed: 42,
        decaySteps: DEFAULT_DECAY_STEPS,
        evalSteps: DEFAULT_EVAL_STEPS,
      }

      const job = await trainingApi.startTraining(payload)
      setJobs((prev) => [job, ...prev])
      setActiveJob(job)
    } catch (cause) {
      setError(toMessage(cause))
    } finally {
      setIsSubmitting(false)
    }
  }, [preset, modelName, trainingMode, sftDataset, valRatio, batchSize, seqLen, stride, maxSteps, lr, warmupSteps, evalInterval, checkpointInterval, dtype])

  const cancelJob = useCallback(async (jobId: string) => {
    try {
      const updated = await trainingApi.cancelJob(jobId)
      setJobs((prev) => prev.map((j) => (j.id === jobId ? updated : j)))
      if (activeJob?.id === jobId) {
        setActiveJob(updated)
        stopStreaming()
      }
    } catch (cause) {
      setError(toMessage(cause))
    }
  }, [activeJob, stopStreaming])

  const resumeJob = useCallback(async (jobId: string, payload?: TrainResumePayload) => {
    try {
      const updated = await trainingApi.resumeTraining(jobId, payload ?? {})
      setJobs((prev) => [updated, ...prev.filter((j) => j.id !== jobId)])
      setActiveJob(updated)
    } catch (cause) {
      setError(toMessage(cause))
    }
  }, [])

  const evaluate = useCallback(async (jobId: string, prompt: string) => {
    setIsEvaluating(true)
    setEvaluationError(null)
    try {
      const result = await trainingApi.evaluate(jobId, {
        prompt,
        maxTokens: 128,
        temperature: 0.7,
        topK: 50,
        topP: 0.9,
        repetitionPenalty: 1.1,
        stopSequences: [],
      })
      setEvalResult(result)
    } catch (cause) {
      setEvaluationError(toMessage(cause))
    } finally {
      setIsEvaluating(false)
    }
  }, [])

  const resolveEvaluationCheckpointId = useCallback(
    (jobId: string): string | undefined => {
      if (evaluationCheckpointId) return evaluationCheckpointId
      const jobCheckpoints = checkpoints.filter(
        (checkpoint) => checkpoint.metadata?.runId === jobId,
      )
      const target = jobCheckpoints.find((checkpoint) => checkpoint.isBest) ?? jobCheckpoints[0]
      return target?.id
    },
    [checkpoints, evaluationCheckpointId],
  )

  const evaluateQuantitative = useCallback(
    async (jobId: string) => {
      setIsEvaluating(true)
      setEvaluationError(null)
      try {
        const report = await modelExportApi.evaluateJob(jobId, {
          checkpointId: resolveEvaluationCheckpointId(jobId),
          evalSteps: evaluationEvalSteps,
          batchSize: evaluationBatchSize,
          stride: evaluationStride > 0 ? evaluationStride : undefined,
        })
        setEvaluationReport(report)
        setEvaluationHistory((previous) => [
          report,
          ...previous.filter((entry) => entry.evaluationId !== report.evaluationId),
        ])
      } catch (cause) {
        setEvaluationError(toMessage(cause))
      } finally {
        setIsEvaluating(false)
      }
    },
    [
      evaluationBatchSize,
      evaluationEvalSteps,
      evaluationStride,
      resolveEvaluationCheckpointId,
    ],
  )

  const runPromptSuite = useCallback(
    async (jobId: string) => {
      const prompts = parsePromptLines(evaluationPromptsText)
      if (prompts.length === 0) {
        setEvaluationError('Ajoutez au moins un prompt (un par ligne).')
        return
      }
      setIsEvaluating(true)
      setEvaluationError(null)
      try {
        const report = await modelExportApi.runPromptSuite({
          checkpointId: resolveEvaluationCheckpointId(jobId),
          prompts,
          maxTokens: 128,
          temperature: 0.7,
          topK: 50,
          topP: 0.9,
          repetitionPenalty: 1.1,
        })
        setEvaluationReport(report)
      } catch (cause) {
        setEvaluationError(toMessage(cause))
      } finally {
        setIsEvaluating(false)
      }
    },
    [evaluationPromptsText, resolveEvaluationCheckpointId],
  )

  const refresh = useCallback(async () => {
    setError(null)
    await Promise.all([loadJobs(), loadPresets(), loadCheckpoints(), loadSftDatasets()])
  }, [loadJobs, loadPresets, loadCheckpoints, loadSftDatasets])

  // Initial load
  useEffect(() => {
    let cancelled = false
    const timer = window.setTimeout(() => {
      void (async () => {
        await Promise.all([loadJobs(), loadPresets(), loadCheckpoints(), loadSftDatasets()])
        if (!cancelled) setIsLoading(false)
      })()
    }, 0)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [loadJobs, loadPresets, loadCheckpoints, loadSftDatasets])

  // Reload evaluation history whenever the selected job changes.
  useEffect(() => {
    if (!activeJobId) {
      return
    }
    const timer = window.setTimeout(() => {
      void loadEvaluations(activeJobId)
    }, 0)
    return () => {
      window.clearTimeout(timer)
    }
  }, [activeJobId, loadEvaluations])

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      stopStreaming()
    }
  }, [stopStreaming])

  return {
    jobs,
    activeJob,
    history,
    checkpoints,
    presets,
    sftDatasets,
    isLoading,
    isSubmitting,
    isStreaming,
    error,
    preset,
    modelName,
    trainingMode,
    sftDataset,
    valRatio,
    batchSize,
    seqLen,
    stride,
    maxSteps,
    lr,
    warmupSteps,
    evalInterval,
    checkpointInterval,
    dtype,
    evalPrompt,
    evalResult,
    isEvaluating,
    evaluationMode,
    evaluationCheckpointId,
    evaluationEvalSteps,
    evaluationBatchSize,
    evaluationStride,
    evaluationReport,
    evaluationHistory,
    evaluationPromptsText,
    evaluationError,
    setEvaluationMode,
    setEvaluationCheckpointId,
    setEvaluationEvalSteps,
    setEvaluationBatchSize,
    setEvaluationStride,
    setEvaluationPromptsText,
    clearEvaluationError,
    loadJobs,
    startTraining,
    cancelJob,
    resumeJob,
    selectJob: selectJobWithHistory,
    dismissJob,
    loadHistory,
    loadCheckpoints,
    loadPresets,
    loadSftDatasets,
    loadEvaluations,
    evaluate,
    evaluateQuantitative,
    runPromptSuite,
    setFormField,
    clearError,
    refresh,
  }
}