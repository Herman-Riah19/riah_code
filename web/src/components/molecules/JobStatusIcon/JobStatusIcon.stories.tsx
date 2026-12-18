import type { Meta, StoryObj } from '@storybook/react'
import { JobStatusIcon } from './JobStatusIcon'

const meta: Meta<typeof JobStatusIcon> = {
  title: 'Molecules/JobStatusIcon',
  component: JobStatusIcon,
  parameters: { layout: 'centered' },
  tags: ['autodocs'],
  argTypes: {
    status: {
      control: 'select',
      options: ['pending', 'running', 'completed', 'failed', 'cancelled'],
      description: 'Statut du job',
    },
    size: { control: 'select', options: ['sm', 'md', 'lg'] },
  },
}

export default meta
type Story = StoryObj<typeof JobStatusIcon>

export const Pending: Story = { args: { status: 'pending' } }
export const Running: Story = { args: { status: 'running' } }
export const Completed: Story = { args: { status: 'completed' } }
export const Failed: Story = { args: { status: 'failed' } }
export const Cancelled: Story = { args: { status: 'cancelled' } }

export const Large: Story = {
  args: { status: 'completed', size: 'lg' },
}
