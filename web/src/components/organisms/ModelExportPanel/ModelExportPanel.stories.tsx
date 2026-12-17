import type { Meta, StoryObj } from '@storybook/react'
import type { CheckpointInfo } from '@/types/training'
import type { ModelExportRecord } from '@/types/evaluation'
import { ModelExportPanel } from './ModelExportPanel'

const checkpoint = {
  id: 'train_abc:step_1000',
  path: 'data/checkpoints/train_abc/checkpoint_step_1000.pt',
  step: 1000,
  epoch: 1,
  loss: 2.1234,
  valLoss: 2.3456,
  modelConfig: {
    vocabSize: 32000,
    maxSeqLen: 512,
    nLayers: 12,
    nHeads: 12,
    nKvHeads: null,
    dim: 768,
    dimFF: null,
    normType: 'layernorm',
    normEps: 1e-5,
    attnImpl: 'sdpa',
    attnDropout: 0,
    residDropout: 0,
    useBias: true,
    useRoPE: false,
    ropeTheta: 10000,
    ropeScaling: null,
    activation: 'gelu',
    ffnDropout: 0,
    tieEmbeddings: true,
    initStd: 0.02,
    dtype: 'bf16',
    compileMode: null,
    eosTokenId: 0,
    bosTokenId: null,
    padTokenId: 1,
    nParams: 125000000,
    headDim: 64,
    resolvedDimFF: 3072,
    resolvedKvHeads: 12,
  },
  trainingConfig: null,
  createdAt: '2026-12-01T10:00:00.000Z',
  isBest: true,
  modelName: 'riah-gpt2',
  metadata: { runId: 'train_abc', tag: 'best' },
} satisfies CheckpointInfo

const exportRecord: ModelExportRecord = {
  exportId: 'export-1234abcd',
  checkpointId: checkpoint.id,
  modelName: checkpoint.modelName,
  path: 'D:/Project/riah_code/data/exports/riah-gpt2-hf',
  files: [
    'config.json',
    'model.safetensors',
    'tokenizer.json',
    'tokenizer_config.json',
    'generation_config.json',
    'README.md',
    'metadata.json',
  ],
  createdAt: '2026-12-01T10:05:00.000Z',
}

const meta: Meta<typeof ModelExportPanel> = {
  title: 'Organisms/ModelExportPanel',
  component: ModelExportPanel,
  parameters: { layout: 'padded' },
  tags: ['autodocs'],
  argTypes: {
    isExporting: { control: 'boolean' },
    isLoading: { control: 'boolean' },
    isImporting: { control: 'boolean' },
    allowImport: { control: 'boolean' },
    outputName: { control: 'text' },
    maxTokens: { control: 'number' },
    onCheckpointChange: { action: 'checkpointChanged' },
    onOutputNameChange: { action: 'outputNameChanged' },
    onMaxTokensChange: { action: 'maxTokensChanged' },
    onExport: { action: 'exportClicked' },
    onRefresh: { action: 'refreshClicked' },
    onImportModelNameChange: { action: 'importModelNameChanged' },
    onImport: { action: 'importClicked' },
    onDismissError: { action: 'errorDismissed' },
  },
}

export default meta
type Story = StoryObj<typeof ModelExportPanel>

export const Default: Story = {
  args: {
    checkpoints: [checkpoint],
    exports: [],
    selectedCheckpointId: checkpoint.id,
    outputName: '',
    maxTokens: 256,
  },
}

export const Loading: Story = {
  args: {
    checkpoints: [checkpoint],
    exports: [],
    isLoading: true,
    isExporting: true,
    selectedCheckpointId: checkpoint.id,
  },
}

export const Success: Story = {
  args: {
    checkpoints: [checkpoint],
    exports: [exportRecord],
    selectedCheckpointId: checkpoint.id,
    outputName: 'riah-gpt2-hf',
    lastExport: exportRecord,
    allowImport: true,
    lastImport: {
      ...checkpoint,
      id: 'gpt2:hf-import',
      modelName: 'gpt2',
      metadata: { source: 'hf-import' },
    },
  },
}

export const Error: Story = {
  args: {
    checkpoints: [checkpoint],
    exports: [],
    selectedCheckpointId: checkpoint.id,
    error: 'Architecture non supportee pour un export GPT-2 (RoPE actif).',
  },
}

export const Disabled: Story = {
  args: {
    checkpoints: [],
    exports: [],
    isExporting: false,
  },
}

export const ImportEnabled: Story = {
  args: {
    checkpoints: [checkpoint],
    exports: [],
    selectedCheckpointId: checkpoint.id,
    allowImport: true,
    importModelName: 'gpt2',
  },
}
