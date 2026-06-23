import { ActionIcon, Group, Paper, Stack, Text } from '@mantine/core'
import { IconChevronLeft, IconChevronRight } from '@tabler/icons-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { MetricLineChart } from './MetricLineChart'
import {
  costSeries,
  drawdownSeries,
  type EquityCostHistory,
  equityReturnSeries,
} from './transforms'

export function ChartCarousel({ history }: { history: EquityCostHistory }) {
  const { t } = useTranslation()
  const charts = [
    { key: 'equity', data: equityReturnSeries(history), color: 'var(--mantine-color-teal-6)' },
    { key: 'drawdown', data: drawdownSeries(history), color: 'var(--mantine-color-red-6)' },
    { key: 'cost', data: costSeries(history), color: 'var(--mantine-color-orange-6)' },
  ]
  const [index, setIndex] = useState(0)
  const n = charts.length
  const active = charts[index]

  return (
    <Paper withBorder p="md">
      <Stack gap="xs">
        <MetricLineChart
          title={t(`charts.${active.key}`)}
          data={active.data}
          color={active.color}
        />
        <Group justify="center" gap="md">
          <ActionIcon
            variant="subtle"
            onClick={() => setIndex((i) => (i - 1 + n) % n)}
            aria-label={t('charts.prev')}
          >
            <IconChevronLeft size={18} />
          </ActionIcon>
          <Text size="xs" c="dimmed">
            {index + 1} / {n}
          </Text>
          <ActionIcon
            variant="subtle"
            onClick={() => setIndex((i) => (i + 1) % n)}
            aria-label={t('charts.next')}
          >
            <IconChevronRight size={18} />
          </ActionIcon>
        </Group>
      </Stack>
    </Paper>
  )
}
