import type { Meta, StoryObj } from '@storybook/react'
import { MetaItem } from './MetaItem'

const meta: Meta<typeof MetaItem> = {
  title: 'Molecules/MetaItem',
  component: MetaItem,
  parameters: { layout: 'centered' },
  tags: ['autodocs'],
  argTypes: {
    icon: { control: 'text', description: 'Nom d icone du registre' },
    label: { control: 'text' },
    value: { control: 'text' },
    mono: { control: 'boolean' },
    size: { control: 'select', options: ['xs', 'sm', 'md', 'lg', 'xl'] },
    labelColor: {
      control: 'select',
      options: ['default', 'muted', 'accent', 'error', 'success', 'warning'],
    },
  },
}

export default meta
type Story = StoryObj<typeof MetaItem>

export const WithLabel: Story = {
  args: {
    icon: 'calendar-icon',
    label: 'Cree le',
    value: '12/12/2026 14:30',
  },
}

export const ValueOnly: Story = {
  args: {
    icon: 'hash-icon',
    value: '12 000 / 100 000',
    mono: true,
  },
}

export const WithoutIcon: Story = {
  args: {
    label: 'Batch size',
    value: '8',
    mono: true,
  },
}

export const AccentValue: Story = {
  args: {
    icon: 'trending-up-icon',
    label: 'Total estime',
    value: '1.2B tokens',
    mono: true,
    labelColor: 'muted',
  },
}
