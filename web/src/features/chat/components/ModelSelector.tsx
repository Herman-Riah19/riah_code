import type React from 'react'
import { Select } from '@/components/atoms/Select'

export interface ModelSelectorProps {
  value?: string
  models: string[]
  onChange: (modelId: string) => void
}

export const ModelSelector: React.FC<ModelSelectorProps> = ({
  value,
  models,
  onChange,
}) => (
  <Select
    aria-label="Modele de generation"
    value={value ?? 'latest'}
    onChange={(event) => onChange(event.target.value)}
    options={[
      { value: 'latest', label: 'Dernier modele' },
      ...models.map((model) => ({ value: model, label: model })),
    ]}
  />
)
