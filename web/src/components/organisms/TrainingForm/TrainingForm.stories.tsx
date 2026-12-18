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
  batchSize: 8,
  seqLen: 512,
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
