import type { Meta, StoryObj } from '@storybook/react'
import { SelectField } from './SelectField'

const meta: Meta<typeof SelectField> = {
  title: 'Molecules/SelectField',
  component: SelectField,
  tags: ['autodocs'],
  argTypes: {
    disabled: { control: 'boolean' },
    helperText: { control: 'text' },
    error: { control: 'text' },
  },
}

export default meta
type Story = StoryObj<typeof SelectField>

export const Default: Story = {
  args: {
    label: 'Precision',
    options: [
      { value: 'fp32', label: 'FP32 (CPU)' },
      { value: 'fp16', label: 'FP16 (GPU)' },
      { value: 'bf16', label: 'BF16 (GPU, recommande)' },
    ],
    value: 'bf16',
  },
}

export const Error: Story = {
  args: {
    label: 'Preset',
    options: [{ value: '', label: 'Selectionnez un preset' }],
    error: 'Choisissez un preset avant de continuer.',
  },
}

export const Disabled: Story = {
  args: {
    label: 'Precision',
    options: [{ value: 'bf16', label: 'BF16 (GPU)' }],
    value: 'bf16',
    disabled: true,
  },
}
