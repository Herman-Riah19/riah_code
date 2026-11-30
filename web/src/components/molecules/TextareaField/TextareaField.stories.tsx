import type { Meta, StoryObj } from '@storybook/react'
import { TextareaField } from './TextareaField'

const meta: Meta<typeof TextareaField> = {
  title: 'Molecules/TextareaField',
  component: TextareaField,
  tags: ['autodocs'],
  argTypes: {
    disabled: { control: 'boolean' },
    minRows: { control: 'number' },
    helperText: { control: 'text' },
    error: { control: 'text' },
  },
}

export default meta
type Story = StoryObj<typeof TextareaField>

export const Default: Story = {
  args: {
    label: 'Texte a analyser',
    placeholder: 'Saisissez votre texte...',
    minRows: 4,
    helperText: 'Le tokenizer affichera les tokens correspondants.',
  },
}

export const Error: Story = {
  args: {
    label: 'Texte a analyser',
    value: '',
    error: 'Le texte ne peut pas etre vide.',
  },
}

export const Disabled: Story = {
  args: {
    label: 'Texte a analyser',
    value: 'Texte en lecture seule.',
    disabled: true,
  },
}
