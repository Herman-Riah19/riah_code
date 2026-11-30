import type { Meta, StoryObj } from '@storybook/react'
import { Button } from '@/components/atoms/Button'
import { Text } from '@/components/atoms/Text'
import { ContentCard } from './ContentCard'

const meta: Meta<typeof ContentCard> = {
  title: 'Molecules/ContentCard',
  component: ContentCard,
  tags: ['autodocs'],
  argTypes: {
    size: { control: 'radio', options: ['default', 'sm'] },
    padded: { control: 'boolean' },
    title: { control: 'text' },
    description: { control: 'text' },
  },
}

export default meta
type Story = StoryObj<typeof ContentCard>

export const Default: Story = {
  args: {
    title: 'Nouvel entrainement',
    description: 'Configurez votre prochain entrainement.',
    children: <Text>Le contenu du panneau est compose par le parent.</Text>,
  },
}

export const WithActionsAndFooter: Story = {
  args: {
    title: 'Corpus',
    description: 'Etat actuel du corpus.',
    action: <Button size="sm" variant="outline">Actualiser</Button>,
    children: <Text>Contenu principal.</Text>,
    footer: <Text size="sm" color="muted">Derniere mise a jour : aujourd hui</Text>,
  },
}

export const Compact: Story = {
  args: {
    title: 'Statistiques',
    size: 'sm',
    padded: false,
    children: <Text>Contenu compact.</Text>,
  },
}
