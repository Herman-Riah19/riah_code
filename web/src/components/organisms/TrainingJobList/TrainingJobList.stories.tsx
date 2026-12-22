import type { Meta, StoryObj } from '@storybook/react'
import { TrainingJobList } from './TrainingJobList'
import type { TrainingJob } from '@/types/training'

const meta: Meta<typeof TrainingJobList> = {
  title: 'Organisms/TrainingJobList',
  component: TrainingJobList,
  parameters: { layout: 'padded' },
  tags: ['autodocs'],
  argTypes: {
    isLoading: { control: 'boolean' },
    onSelect: { action: 'jobSelected' },
    onCancel: { action: 'jobCancelled' },
    onResume: { action: 'jobResumed' },
    onRefresh: { action: 'refreshClicked' },
  },
}

export default meta
type Story = StoryObj<typeof TrainingJobList>

const makeJob = (overrides: Partial<TrainingJob>): TrainingJob => ({
  id: 'train_abc123',
  jobType: 'training',
  status: 'running',
  config: {
    trainingConfig: {
      modelConfig: {
        vocabSize: 32000,
        maxSeqLen: 2048,
        nLayers: 12,
        nHeads: 12,
        nKvHeads: null,
        dim: 768,
        dimFF: null,
        normType: 'rmsnorm',
        normEps: 1e-5,
        attnImpl: 'sdpa',
        attnDropout: 0,
        residDropout: 0,
        useBias: false,
        useRoPE: true,
        ropeTheta: 10000,
        ropeScaling: null,
        activation: 'swiglu',
        ffnDropout: 0,
        tieEmbeddings: true,
        initStd: 0.02,
        dtype: 'bf16',
        compileMode: 'default',
        eosTokenId: 0,
        bosTokenId: null,
        padTokenId: 1,
        nParams: 125_000_000,
        headDim: 64,
        resolvedDimFF: 3072,
        resolvedKvHeads: 12,
      },
      trainShards: ['shard_000001.bin'],
      valShards: [],
      trainingMode: 'pretrain',
      sftDatasetPath: null,
      valRatio: 0.1,
      modelName: 'default',
      batchSize: 8,
      microBatchSize: null,
      seqLen: 512,
      numWorkers: 0,
      optimizer: 'adamw',
      lr: 3e-4,
      minLr: 3e-5,
      weightDecay: 0.1,
      beta1: 0.9,
      beta2: 0.95,
      eps: 1e-8,
      gradClip: 1,
      scheduler: 'cosine_warmup',
      warmupSteps: 2000,
      decaySteps: 100000,
      maxSteps: 100000,
      maxEpochs: null,
      gradientAccumulationSteps: 1,
      evalInterval: 1000,
      evalSteps: 100,
      logInterval: 10,
      checkpointDir: '/checkpoints/train_abc123',
      checkpointInterval: 5000,
      keepLastNCheckpoints: 3,
      saveOptimizer: true,
      saveRng: true,
      dtype: 'bf16',
      useGradScaler: true,
      compileModel: false,
      tensorboard: false,
      labelSmoothing: 0,
      seed: 42,
    },
    modelName: 'default',
    runId: 'train_abc123',
  },
  userId: 'user-1',
  createdAt: new Date(Date.now() - 3600000).toISOString(),
  startedAt: new Date(Date.now() - 1800000).toISOString(),
  finishedAt: null,
  progress: {
    step: 45000,
    epoch: 45,
    maxSteps: 100000,
    progress: 0.45,
    loss: 1.85,
    bestValLoss: 2.12,
    tokensSeen: 2_304_000_000,
    tokensPerSecond: 19800,
    elapsedSeconds: 7200,
    etaSeconds: 8800,
    learningRate: 1.2e-4,
    cancelled: false,
  },
  error: null,
  resumeFrom: null,
  result: null,
  ...overrides,
})

export const MixedJobs: Story = {
  args: {
    jobs: [
      makeJob({}),
      makeJob({
        id: 'train_done456',
        status: 'completed',
        progress: { ...makeJob({}).progress, step: 100000, progress: 1 },
        result: {
          steps: 100000,
          bestValLoss: 1.58,
          tokensSeen: 5_120_000_000,
          elapsedSeconds: 12600,
          finalLoss: 1.42,
          checkpointDir: '/checkpoints/train_done456',
          finalCheckpoint: '/checkpoints/train_done456/final.pt',
          cancelled: false,
        },
      }),
      makeJob({
        id: 'train_fail789',
        status: 'failed',
        error: 'CUDA out of memory. Try reducing batch size.',
      }),
    ],
    activeJobId: 'train_abc123',
    onRefresh: () => {},
  },
}

export const Loading: Story = {
  args: {
    jobs: [],
    isLoading: true,
  },
}

export const Empty: Story = {
  args: {
    jobs: [],
    onRefresh: () => {},
  },
}
