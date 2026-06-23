import { Group, Paper, SimpleGrid, Stack, Text, Tooltip } from '@mantine/core'
import { IconInfoCircle } from '@tabler/icons-react'
import { useTranslation } from 'react-i18next'
import type { MetricsOut } from '../../../api/types'
import { formatPercent, formatRatio } from './format'

type Item = { key: string; value: number | null; kind: 'percent' | 'ratio' }

export function MetricsPanel({ metrics }: { metrics: MetricsOut }) {
  const { t } = useTranslation()
  const items: Item[] = [
    { key: 'total_return', value: metrics.total_return, kind: 'percent' },
    { key: 'ann_return', value: metrics.ann_return, kind: 'percent' },
    { key: 'ann_volatility', value: metrics.ann_volatility, kind: 'percent' },
    { key: 'sharpe', value: metrics.sharpe, kind: 'ratio' },
    { key: 'max_drawdown', value: metrics.max_drawdown, kind: 'percent' },
    { key: 'avg_turnover', value: metrics.avg_turnover, kind: 'percent' },
    { key: 'total_cost', value: metrics.total_cost, kind: 'percent' },
  ]

  return (
    <SimpleGrid cols={{ base: 2, sm: 3, lg: 4 }}>
      {items.map((item) => (
        <Paper key={item.key} withBorder p="sm">
          <Stack gap={2}>
            <Group gap={4} wrap="nowrap">
              <Text size="xs" c="dimmed">
                {t(`metrics.${item.key}`)}
              </Text>
              <Tooltip label={t(`metricsHelp.${item.key}`)} multiline w={220} withArrow>
                <IconInfoCircle size={13} color="var(--mantine-color-dimmed)" />
              </Tooltip>
            </Group>
            <Text fw={600} size="lg">
              {item.kind === 'percent' ? formatPercent(item.value) : formatRatio(item.value)}
            </Text>
          </Stack>
        </Paper>
      ))}
    </SimpleGrid>
  )
}
