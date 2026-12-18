import type { Meta, StoryObj } from '@storybook/react'
import { ProgressBar } from './ProgressBar'

const meta: Meta<typeof ProgressBar> = {
  title: 'Atoms/ProgressBar',
  component: ProgressBar,
  parameters: { layout: 'padded' },
  tags: ['autodocs'],
  argTypes: {
    value: { control: { type: 'range', min: 0, max: 100, step: 1 } },
    max: { control: 'number' },
    size: {
      control: 'select',
      options: ['xs', 'sm', 'md', 'lg'],
      description: 'Hauteur de la barre',
    },
    variant: {
      control: 'select',
      options: ['accent', 'success', 'warning', 'error', 'muted'],
      description: 'Couleur de remplissage',
    },
    showValue: { control: 'boolean' },
    label: { control: 'text' },
  },
}

export default meta
type Story = StoryObj<typeof ProgressBar>

export const Default: Story = {
  args: {
    value: 45,
    label: 'Progression de l entrainement',
  },
}

export const WithValue: Story = {
  args: {
    value: 72,
    showValue: true,
    label: 'Progression de l entrainement',
  },
}

export const Small: Story = {
  args: {
    value: 30,
    size: 'xs',
    showValue: true,
  },
}

export const Complete: Story = {
  args: {
    value: 100,
    variant: 'success',
    showValue: true,
    label: 'Termine',
  },
}

export const OutOfRange: Story = {
  args: {
    value: 140,
    max: 100,
    variant: 'warning',
    showValue: true,
  },
}
