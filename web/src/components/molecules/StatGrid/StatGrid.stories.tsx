import type { Meta, StoryObj } from '@storybook/react'
import { StatGrid } from './StatGrid'

const meta: Meta<typeof StatGrid> = {
  title: 'Molecules/StatGrid',
  component: StatGrid,
  parameters: { layout: 'padded' },
  tags: ['autodocs'],
  argTypes: {
    variant: {
      control: 'select',
      options: ['card', 'tile'],
      description: 'Presentation des metriques',
    },
    columns: {
      control: 'select',
      options: [1, 2, 3, 4],
      description: 'Colonnes sur grand ecran',
    },
  },
}

export default meta
type Story = StoryObj<typeof StatGrid>

const ITEMS = [
  { label: 'Jobs actifs', value: 3, hint: 'En cours ou en attente' },
  { label: 'Termines', value: 42, hint: 'Entrainements reussis' },
  { label: 'Echecs', value: 2, hint: 'Jobs en erreur' },
  { label: 'Checkpoints', value: 18, hint: 'Sauvegardes disponibles' },
]

export const Cards: Story = {
  args: {
    items: ITEMS,
    variant: 'card',
    columns: 4,
  },
}

export const Tiles: Story = {
  args: {
    items: ITEMS,
    variant: 'tile',
    columns: 4,
  },
}

export const WithBadges: Story = {
  args: {
    items: [
      {
        label: 'Statut',
        value: 'Operationnel',
        hint: 'Dernier entrainement',
        badge: { variant: 'success', label: 'OK' },
      },
      {
        label: 'Progression',
        value: '72 %',
        hint: 'Step 72 000 / 100 000',
        badge: { variant: 'accent', label: 'En cours' },
      },
      {
        label: 'Erreurs',
        value: 0,
        hint: 'Aucune erreur detectee',
        badge: { variant: 'muted', label: 'Sain' },
      },
    ],
    variant: 'card',
    columns: 3,
  },
}
