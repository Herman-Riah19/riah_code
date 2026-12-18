import type { Meta, StoryObj } from '@storybook/react'
import { TrainingCheckpointList } from './TrainingCheckpointList'
import type { CheckpointInfo, ModelConfig } from '@/types/training'

const meta: Meta<typeof TrainingCheckpointList> = {
  title: 'Organisms/TrainingCheckpointList',
  component: TrainingCheckpointList,
  parameters: { layout: 'padded' },
  tags: ['autodocs'],
  argTypes: {
    onRefresh: { action: 'refreshClicked' },
  },
}

export default meta
type Story = StoryObj<typeof TrainingCheckpointList>

const modelConfig: ModelConfig = {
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
}

const checkpoints: CheckpointInfo[] = [
  {
    id: 'train_abc:step_45000',
    path: '/checkpoints/train_abc/step_45000.pt',
    step: 45000,
    epoch: 45,
    loss: 1.85,
    valLoss: 2.12,
    modelConfig,
    trainingConfig: null,
    createdAt: new Date(Date.now() - 1800000).toISOString(),
    isBest: true,
    modelName: 'default',
    metadata: {},
  },
  {
    id: 'train_abc:step_40000',
    path: '/checkpoints/train_abc/step_40000.pt',
    step: 40000,
    epoch: 40,
    loss: 1.95,
    valLoss: null,
    modelConfig,
    trainingConfig: null,
    createdAt: new Date(Date.now() - 3600000).toISOString(),
    isBest: false,
    modelName: 'default',
    metadata: {},
  },
]

export const Default: Story = {
  args: {
    checkpoints,
    onRefresh: () => {},
  },
}

export const Empty: Story = {
  args: {
    checkpoints: [],
    onRefresh: () => {},
  },
}
