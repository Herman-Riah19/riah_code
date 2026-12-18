import type { Meta, StoryObj } from '@storybook/react'
import { JobStatusBadge } from './JobStatusBadge'

const meta: Meta<typeof JobStatusBadge> = {
  title: 'Molecules/JobStatusBadge',
  component: JobStatusBadge,
  parameters: { layout: 'centered' },
  tags: ['autodocs'],
  argTypes: {
    status: {
      control: 'select',
      options: ['pending', 'running', 'completed', 'failed', 'cancelled'],
      description: 'Statut du job',
    },
    size: { control: 'select', options: ['sm', 'md', 'lg'] },
    dot: { control: 'boolean' },
  },
}

export default meta
type Story = StoryObj<typeof JobStatusBadge>

export const Pending: Story = { args: { status: 'pending' } }
export const Running: Story = { args: { status: 'running' } }
export const Completed: Story = { args: { status: 'completed' } }
export const Failed: Story = { args: { status: 'failed' } }
export const Cancelled: Story = { args: { status: 'cancelled' } }

export const WithoutDot: Story = {
  args: { status: 'running', dot: false },
}
