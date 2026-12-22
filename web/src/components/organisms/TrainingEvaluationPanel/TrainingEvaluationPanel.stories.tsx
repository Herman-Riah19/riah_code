import type { Meta, StoryObj } from '@storybook/react'
import { TrainingEvaluationPanel } from './TrainingEvaluationPanel'

const meta: Meta<typeof TrainingEvaluationPanel> = {
  title: 'Organisms/TrainingEvaluationPanel',
  component: TrainingEvaluationPanel,
  parameters: { layout: 'padded' },
  tags: ['autodocs'],
  argTypes: {
    hasActiveJob: { control: 'boolean' },
    isEvaluating: { control: 'boolean' },
    prompt: { control: 'text' },
    onPromptChange: { action: 'promptChanged' },
    onEvaluate: { action: 'evaluateClicked' },
    onSuggestionSelect: { action: 'suggestionSelected' },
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

export const WithResult: Story = {
  args: {
    hasActiveJob: true,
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

export const Generating: Story = {
  args: {
    hasActiveJob: true,
    prompt: 'Que sais-tu sur Madagascar ?',
    isEvaluating: true,
    result: null,
  },
}

export const NoJob: Story = {
  args: {
    hasActiveJob: false,
    prompt: '',
    result: null,
  },
}
