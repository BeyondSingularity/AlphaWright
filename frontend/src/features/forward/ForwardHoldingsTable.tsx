import { Box, Group, Paper, Stack, Text } from '@mantine/core'
import { useTranslation } from 'react-i18next'
import type { ForwardPosition } from '../../api/forward'
import { formatPercent, formatRubles } from '../tests/shared/format'

const LONG = 'var(--mantine-color-teal-6)'
const SHORT = 'var(--mantine-color-red-6)'
const TRACK = 'var(--mantine-color-default-border)'

export function ForwardHoldingsTable({
  positions,
  portfolioValue,
}: {
  positions: Record<string, ForwardPosition>
  portfolioValue: number
}) {
  const { t } = useTranslation()
  const held = Object.entries(positions).filter(([, p]) => p.lots !== 0)
  held.sort((a, b) => Math.abs(b[1].value) - Math.abs(a[1].value))
  const maxAbs = held.reduce((m, [, p]) => Math.max(m, Math.abs(p.value)), 0)

  if (held.length === 0) {
    return (
      <Text size="sm" c="dimmed">
        {t('forward.noHoldings')}
      </Text>
    )
  }

  return (
    <Paper withBorder p="md">
      <Text fw={500} size="sm" mb="xs">
        {t('forward.holdings.title')}
      </Text>
      <Stack gap={6}>
        {held.map(([ticker, p]) => {
          const capPct = portfolioValue > 0 ? p.value / portfolioValue : null
          const barPct = maxAbs > 0 ? (Math.abs(p.value) / maxAbs) * 100 : 0
          return (
            <Group key={ticker} gap="xs" wrap="nowrap">
              <Text size="xs" ff="monospace" w={52} truncate style={{ flexShrink: 0 }}>
                {ticker}
              </Text>
              <Box
                style={{
                  flex: 1,
                  minWidth: 24,
                  height: 14,
                  background: TRACK,
                  borderRadius: 2,
                }}
              >
                <Box
                  style={{
                    width: `${barPct}%`,
                    height: '100%',
                    background: p.value > 0 ? LONG : SHORT,
                    borderRadius: 2,
                  }}
                />
              </Box>
              <Text size="xs" ta="right" style={{ flexShrink: 0 }}>
                {formatRubles(p.value)}{' '}
                <Text span c="dimmed">
                  ({formatPercent(capPct)} ·{' '}
                  {t('forward.holdings.lots', { count: Math.abs(p.lots) })})
                </Text>
              </Text>
            </Group>
          )
        })}
      </Stack>
    </Paper>
  )
}
