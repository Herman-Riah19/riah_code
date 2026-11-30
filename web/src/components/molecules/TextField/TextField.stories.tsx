import type { Meta, StoryObj } from '@storybook/react'
import { TextField } from './TextField'

const meta: Meta<typeof TextField> = {
  title: 'Molecules/TextField',
  component: TextField,
  tags: ['autodocs'],
  argTypes: {
    type: {
      control: 'select',
      options: ['text', 'number', 'email', 'password'],
    },
    disabled: { control: 'boolean' },
    helperText: { control: 'text' },
    error: { control: 'text' },
  },
}

export default meta
type Story = StoryObj<typeof TextField>

export const Default: Story = {
  args: {
    label: 'Nom du modele',
    placeholder: 'default',
    helperText: 'Identifiant lisible du modele.',
  },
}

export const NumberInput: Story = {
  args: {
    label: 'Warmup steps',
    type: 'number',
    value: 500,
    min: 0,
  },
}

export const Error: Story = {
  args: {
    label: 'Adresse e-mail',
    type: 'email',
    value: 'invalide',
    error: 'Saisissez une adresse e-mail valide.',
  },
}

export const Disabled: Story = {
  args: {
    label: 'Nom du modele',
    value: 'locked-model',
    disabled: true,
  },
}
