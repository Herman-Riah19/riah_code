import type { Meta, StoryObj } from '@storybook/react'
import { Card } from './Card'
import { CardAction } from './CardAction'
import { CardContent } from './CardContent'
import { CardDescription } from './CardDescription'
import { CardFooter } from './CardFooter'
import { CardHeader } from './CardHeader'
import { CardTitle } from './CardTitle'
import { Button } from '../Button/Button'
import { Box } from '../Box/Box'
import { Heading } from '../Heading/Heading'
import { Text } from '../Text/Text'

const meta: Meta<typeof Card> = {
  title: 'Atoms/Card',
  component: Card,
  parameters: {
    layout: 'centered',
  },
  tags: ['autodocs'],
  argTypes: {
    className: {
      control: 'text',
      description: 'Classes CSS additionnelles',
    },
    size: {
      control: 'radio',
      options: ['default', 'sm'],
      description: 'Espacement interne de la carte',
    },
  },
}

export default meta
type Story = StoryObj<typeof Card>

export const Default: Story = {
  args: {
    children: (
      <>
        <CardHeader>
          <CardTitle>Titre de la carte</CardTitle>
          <CardDescription>Description concise de la carte.</CardDescription>
          <CardAction>
            <Button size="sm" variant="outline">Action</Button>
          </CardAction>
        </CardHeader>
        <CardContent>
          <Text size="md" color="muted">
            Contenu principal composé par le parent.
          </Text>
        </CardContent>
      </>
    ),
  },
}

export const WithFooter: Story = {
  args: {
    children: (
      <>
        <CardHeader>
          <CardTitle>Carte avec pied de page</CardTitle>
          <CardDescription>Exemple avec le slot de pied.</CardDescription>
        </CardHeader>
        <CardContent>
          <Text size="md" color="muted">
            Contenu principal de la carte.
          </Text>
        </CardContent>
        <CardFooter>
          <Text size="sm" color="muted">
            Pied de carte
          </Text>
        </CardFooter>
      </>
    ),
  },
}

export const Interactive: Story = {
  args: {
    children: (
      <Box padding="md">
        <Heading level={3} size="lg" weight="semibold" color="accent">
          Carte interactive
        </Heading>
        <Text size="md" color="muted">
          Contenu de la carte interactive.
        </Text>
      </Box>
    ),
  },
}

export const Small: Story = {
  args: {
    size: 'sm',
    children: (
      <>
        <CardHeader>
          <CardTitle>Carte compacte</CardTitle>
          <CardDescription>Espacement reduit.</CardDescription>
        </CardHeader>
        <CardContent>
          <Text>Contenu de la carte compacte.</Text>
        </CardContent>
      </>
    ),
  },
}
