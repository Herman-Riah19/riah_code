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
    prompt: "Qu'est-ce que l'intelligence artificielle ?",
    result: null,
  },
}

export const WithResult: Story = {
  args: {
    hasActiveJob: true,
    prompt: 'Resume l histoire de France en 100 mots.',
    result: {
      prompt: 'Resume l histoire de France en 100 mots.',
      completion:
        "L'histoire de France commence avec les Gaulois, puis la conquete romaine...",
      text: "L'histoire de France commence avec les Gaulois...",
      generatedTokens: 128,
      checkpointId: 'train_abc:best',
    },
  },
}

export const Generating: Story = {
  args: {
    hasActiveJob: true,
    prompt: 'Explique la relativite generale simplement.',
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
