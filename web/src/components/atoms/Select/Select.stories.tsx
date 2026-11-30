import type { Meta, StoryObj } from '@storybook/react'
import { Select } from './Select'
import { Box } from '../Box/Box'
import { Text } from '../Text/Text'

const meta: Meta<typeof Select> = {
  title: 'Atoms/Select',
  component: Select,
  parameters: {
    layout: 'centered',
  },
  tags: ['autodocs'],
  argTypes: {
    variant: {
      control: 'radio',
      options: ['default', 'error', 'success'],
      description: 'Etat visuel du champ de selection',
    },
    className: {
      control: 'text',
      description: 'Classes CSS additionnelles',
    },
  },
}

export default meta
type Story = StoryObj<typeof Select>

export const Default: Story = {
  args: {
    options: [
      { value: '', label: 'Selectionnez une option' },
      { value: 'option1', label: 'Option 1' },
      { value: 'option2', label: 'Option 2' },
      { value: 'option3', label: 'Option 3' },
    ],
  },
}

export const WithLabel: Story = {
  render: () => (
    <Box padding="md">
      <Box margin="md">
        <Text size="sm" weight="medium" color="default">
          Choisir une option
        </Text>
      </Box>
      <Select
        options={[
          { value: '', label: 'Selectionnez une option' },
          { value: 'option1', label: 'Option 1' },
          { value: 'option2', label: 'Option 2' },
        ]}
      />
    </Box>
  ),
  args: {},
}

export const Disabled: Story = {
  args: {
    disabled: true,
    options: [
      { value: '', label: 'Desactive' },
      { value: 'option1', label: 'Option 1' },
    ],
  },
}

export const Error: Story = {
  args: {
    variant: 'error',
    options: [
      { value: '', label: 'Selectionnez une option' },
      { value: 'option1', label: 'Option 1' },
    ],
    'aria-invalid': true,
  },
}
