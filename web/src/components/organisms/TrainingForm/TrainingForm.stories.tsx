import type { Meta, StoryObj } from '@storybook/react'
import { TrainingForm } from './TrainingForm'

const meta: Meta<typeof TrainingForm> = {
  title: 'Organisms/TrainingForm',
  component: TrainingForm,
  parameters: { layout: 'padded' },
  tags: ['autodocs'],
  argTypes: {
    isSubmitting: { control: 'boolean' },
    onChange: { action: 'fieldChanged' },
    onSubmit: { action: 'submitted' },
  },
}

export default meta
type Story = StoryObj<typeof TrainingForm>

const values = {
  preset: '125M',
  modelName: 'default',
  trainingMode: 'pretrain' as const,
  sftDataset: '',
  valRatio: 0.1,
  batchSize: 8,
  seqLen: 512,
  stride: 0,
  maxSteps: 100000,
  lr: 3e-4,
  warmupSteps: 2000,
  evalInterval: 1000,
  checkpointInterval: 5000,
  dtype: 'bf16' as const,
}

export const Default: Story = {
  args: {
    values,
  },
}

export const Submitting: Story = {
  args: {
    values,
    isSubmitting: true,
  },
}

export const TinyPreset: Story = {
  args: {
    values: {
      ...values,
      preset: 'tiny',
      batchSize: 16,
      seqLen: 128,
      maxSteps: 10000,
      dtype: 'fp32',
    },
  },
}

export const SftMode: Story = {
  args: {
    values: {
      ...values,
      trainingMode: 'sft',
      sftDataset: 'corpus-chat-fr-en-mg.jsonl',
    },
    sftDatasets: [
      {
        name: 'corpus-chat-fr-en-mg.jsonl',
        path: 'data/sft/corpus-chat-fr-en-mg.jsonl',
        sizeBytes: 524288,
        exampleCount: 1200,
        messageCount: 2400,
        assistantMessageCount: 1200,
        characterCount: 420000,
      },
      {
        name: 'malagasy-chat.jsonl',
        path: 'data/sft/malagasy-chat.jsonl',
        sizeBytes: 262144,
        exampleCount: 600,
        messageCount: 1200,
        assistantMessageCount: 600,
        characterCount: 210000,
      },
    ],
  },
}

export const SftModeWithoutDataset: Story = {
  args: {
    values: {
      ...values,
      trainingMode: 'sft',
      sftDataset: '',
    },
    sftDatasets: [],
  },
}
