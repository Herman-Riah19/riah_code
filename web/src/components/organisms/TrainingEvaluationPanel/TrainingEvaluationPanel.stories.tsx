import type { Meta, StoryObj } from '@storybook/react'
import type { EvaluationReport } from '@/types/evaluation'
import { TrainingEvaluationPanel } from './TrainingEvaluationPanel'

const quantitativeReport: EvaluationReport = {
  evaluationId: 'eval-abc123',
  checkpointId: 'train_abc:best',
  jobId: 'train_abc',
  modelName: 'riah-gpt2',
  evalLoss: 2.4123,
  perplexity: 11.16,
  tokensEvaluated: 131072,
  durationSeconds: 12.4,
  evalSteps: 32,
  batchSize: 8,
  stride: 512,
  promptResults: [],
  createdAt: '2026-12-01T10:15:00.000Z',
}

const promptReport: EvaluationReport = {
  evaluationId: 'eval-prompts456',
  checkpointId: 'train_abc:best',
  jobId: null,
  modelName: 'riah-gpt2',
  evalLoss: null,
  perplexity: null,
  tokensEvaluated: 0,
  durationSeconds: 4.2,
  evalSteps: 0,
  batchSize: 1,
  stride: null,
  promptResults: [
    {
      prompt: 'Qui est Jesus-Christ ?',
      completion:
        'Jesus-Christ est le Fils de Dieu fait homme, ne a Bethleem et mort sur la croix.',
      finishReason: 'eos',
      generatedTokens: 42,
    },
    {
      prompt: 'Que sais-tu sur Madagascar ?',
      completion: 'Madagascar est une grande ile situee dans l ocean Indien...',
      finishReason: 'maxTokens',
      generatedTokens: 128,
    },
  ],
  createdAt: '2026-12-01T10:20:00.000Z',
}

const meta: Meta<typeof TrainingEvaluationPanel> = {
  title: 'Organisms/TrainingEvaluationPanel',
  component: TrainingEvaluationPanel,
  parameters: { layout: 'padded' },
  tags: ['autodocs'],
  argTypes: {
    hasActiveJob: { control: 'boolean' },
    isEvaluating: { control: 'boolean' },
    mode: { control: 'select', options: ['qualitative', 'quantitative', 'prompts'] },
    prompt: { control: 'text' },
    promptsText: { control: 'text' },
    onPromptChange: { action: 'promptChanged' },
    onEvaluate: { action: 'evaluateClicked' },
    onSuggestionSelect: { action: 'suggestionSelected' },
    onModeChange: { action: 'modeChanged' },
    onCheckpointChange: { action: 'checkpointChanged' },
    onEvalStepsChange: { action: 'evalStepsChanged' },
    onBatchSizeChange: { action: 'batchSizeChanged' },
    onStrideChange: { action: 'strideChanged' },
    onPromptsTextChange: { action: 'promptsTextChanged' },
    onRunQuantitative: { action: 'quantitativeClicked' },
    onRunPromptSuite: { action: 'promptSuiteClicked' },
    onDismissError: { action: 'errorDismissed' },
  },
}

export default meta
type Story = StoryObj<typeof TrainingEvaluationPanel>

export const Default: Story = {
  args: {
    hasActiveJob: true,
    prompt: 'Qui est Jesus-Christ ?',
    result: null,
  },
}

export const Loading: Story = {
  args: {
    hasActiveJob: true,
    mode: 'quantitative',
    prompt: '',
    result: null,
    isEvaluating: true,
    evalSteps: 50,
    batchSize: 8,
    stride: 0,
  },
}

export const Success: Story = {
  args: {
    hasActiveJob: true,
    mode: 'qualitative',
    prompt: 'Qui est Jesus-Christ ?',
    result: {
      prompt: 'Qui est Jesus-Christ ?',
      completion:
        'Jesus-Christ est le Fils de Dieu fait homme, ne a Bethleem et mort sur la croix pour le salut des hommes.',
      text: 'Jesus-Christ est le Fils de Dieu fait homme...',
      generatedTokens: 128,
      checkpointId: 'train_abc:best',
    },
  },
}

export const Error: Story = {
  args: {
    hasActiveJob: true,
    mode: 'quantitative',
    prompt: '',
    result: null,
    error: 'Aucun shard de validation disponible pour ce checkpoint',
  },
}

export const Disabled: Story = {
  args: {
    hasActiveJob: false,
    prompt: '',
    result: null,
  },
}

export const Quantitative: Story = {
  args: {
    hasActiveJob: true,
    mode: 'quantitative',
    prompt: '',
    result: null,
    evalSteps: 50,
    batchSize: 8,
    stride: 0,
    report: quantitativeReport,
    history: [quantitativeReport],
    comparison: [
      {
        rank: 1,
        checkpointId: 'train_abc:best',
        modelName: 'riah-gpt2',
        step: 1000,
        valLoss: 2.4123,
        perplexity: 11.16,
        isBest: true,
      },
      {
        rank: 2,
        checkpointId: 'train_abc:step-500',
        modelName: 'riah-gpt2',
        step: 500,
        valLoss: 2.5011,
        perplexity: 12.2,
        isBest: false,
      },
    ],
  },
}

export const PromptSuite: Story = {
  args: {
    hasActiveJob: true,
    mode: 'prompts',
    prompt: '',
    result: null,
    promptsText: 'Qui est Jesus-Christ ?\nQue sais-tu sur Madagascar ?',
    report: promptReport,
  },
}
