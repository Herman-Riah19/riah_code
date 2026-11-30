import type React from 'react'
import { Badge } from '@/components/atoms/Badge'
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from '@/components/atoms/Card'
import { Flex } from '@/components/atoms/Flex'
import { Icon } from '@/components/atoms/Icon'
import { Text } from '@/components/atoms/Text'
import { Divider } from '@/components/atoms/Divider'
import { formatBytes, formatNumber, formatDate } from '@/utils/format'
import type { CorpusDataset } from '@/types/corpus'

export interface ResourceCardProps {
  dataset: CorpusDataset
  onClick?: () => void
  className?: string
}

export const ResourceCard: React.FC<ResourceCardProps> = ({
  dataset,
  onClick,
  className,
}) => {
  return (
    <Card
      className={[
        'transition-all hover:shadow-md cursor-pointer focus:outline-none focus:ring-2 focus:ring-ring',
        className,
      ]
        .filter(Boolean)
        .join(' ')}
      onClick={onClick}
      role={onClick ? 'button' : undefined}
      tabIndex={onClick ? 0 : undefined}
    >
      <CardHeader>
        <CardTitle className="flex items-center gap-sm truncate">
          <Flex align="center" justify="center" className="h-8 w-8 rounded-lg bg-accent text-accent-foreground flex-shrink-0">
            <Icon name="database-icon" size="md" color="inherit" aria-hidden />
          </Flex>
          {dataset.source}
        </CardTitle>
        {dataset.languages.length > 0 && (
          <Flex align="center" gap="xs" wrap>
            {dataset.languages.map((lang) => (
              <Badge key={lang} variant="accent" size="sm">
                {lang.toUpperCase()}
              </Badge>
            ))}
          </Flex>
        )}
      </CardHeader>
      <CardContent>
        <Flex align="start" justify="between" gap="sm" className="mb-3">
          <Text size="xs" color="muted" className="flex-shrink-0 whitespace-nowrap">
            MAJ {formatDate(dataset.updatedAt)}
          </Text>
        </Flex>
        <Divider />
        <Flex align="center" justify="between" gap="md" wrap className="text-sm">
          <Flex className="items-center gap-2">
            <Icon name="file-text-icon" size="xs" color="muted" aria-hidden />
            <Text weight="medium" color="default">
              {formatNumber(dataset.documentCount)} documents
            </Text>
          </Flex>
          <Flex className="items-center gap-2">
            <Icon name="hard-drive-icon" size="xs" color="muted" aria-hidden />
            <Text weight="medium" color="default">
              {formatBytes(dataset.totalSizeBytes)}
            </Text>
          </Flex>
        </Flex>
        <Text
          size="xs"
          color="muted"
          className="mt-2 truncate font-mono"
          style={{ opacity: 0.8 }}
        >
          {dataset.path}
        </Text>
      </CardContent>
    </Card>
  )
}

ResourceCard.displayName = 'ResourceCard'
