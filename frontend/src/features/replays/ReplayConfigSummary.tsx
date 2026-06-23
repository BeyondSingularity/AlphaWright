import { Group, Paper, Text } from '@mantine/core'
import { useTranslation } from 'react-i18next'
import type { ReplaySummary } from '../../api/replays'
import { formatDate } from '../../lib/datetime'
import { formatUniverse } from '../tests/shared/format'

export function ReplayConfigSummary({ replay }: { replay: ReplaySummary }) {
  const { t } = useTranslation()
  const p = replay.params

  const items: [string, string][] = [
    [t('config.universe'), formatUniverse(replay.universe)],
    [
      t('replay.result.period'),
      `${formatDate(replay.period_start)} – ${formatDate(replay.period_end)}`,
    ],
    [t('config.aggressiveness'), p.aggressiveness.toFixed(2)],
    [t('config.cap'), p.cap !== null ? `${(p.cap * 100).toFixed(0)}%` : '—'],
    [t('config.capital'), p.capital.toLocaleString()],
    [t('config.tariff'), t(`config.${p.tariff}`)],
  ]

  return (
    <Paper withBorder p="sm">
      <Group gap="md" wrap="wrap">
        {items.map(([label, value]) => (
          <Text key={label} size="sm">
            <Text span c="dimmed">
              {label}:
            </Text>{' '}
            {value}
          </Text>
        ))}
      </Group>
    </Paper>
  )
}
