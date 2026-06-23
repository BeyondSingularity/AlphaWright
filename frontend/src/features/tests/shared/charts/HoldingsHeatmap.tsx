import { Box, Group, Paper, Stack, Text } from '@mantine/core'
import { type MouseEvent, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { formatDate } from '../../../../lib/datetime'
import type { HeatmapData } from './transforms'

const LONG = 'var(--mantine-color-teal-6)'
const SHORT = 'var(--mantine-color-red-6)'
const AXIS = 'var(--mantine-color-dimmed)'
const GRID = 'var(--mantine-color-default-border)'
const CELL_W = 6
const CELL_H = 15
const LABEL_W = 60
const MIN_OPACITY = 0.12 
const DATE_TICK_STEP = 21 

interface Hover {
  row: number
  col: number
  x: number
  y: number
}

export function HoldingsHeatmap({
  data,
  formatValue,
}: {
  data: HeatmapData
  formatValue: (n: number) => string
}) {
  const { t } = useTranslation()
  const [hover, setHover] = useState<Hover | null>(null)
  const { tickers, timestamps, color, raw } = data

  if (tickers.length === 0) {
    return (
      <Paper withBorder p="md">
        <Text size="sm" c="dimmed" ta="center">
          {t('charts.holdingsEmpty')}
        </Text>
      </Paper>
    )
  }

  const nDays = timestamps.length
  const width = nDays * CELL_W
  const height = tickers.length * CELL_H

  const dateTicks: number[] = []
  for (let j = 0; j < nDays; j += DATE_TICK_STEP) dateTicks.push(j)

  const onMove = (e: MouseEvent<SVGSVGElement>) => {
    const rect = e.currentTarget.getBoundingClientRect()
    const col = Math.floor((e.clientX - rect.left) / CELL_W)
    const row = Math.floor((e.clientY - rect.top) / CELL_H)
    if (row >= 0 && row < tickers.length && col >= 0 && col < nDays && raw[row][col] !== null) {
      setHover({ row, col, x: e.clientX - rect.left, y: e.clientY - rect.top })
    } else {
      setHover(null)
    }
  }

  return (
    <Paper withBorder p="md">
      <Stack gap={2}>
        <Text fw={500} size="sm" ta="center">
          {t('charts.holdings')}
        </Text>
        <Text size="xs" c="dimmed" ta="center">
          {t('charts.holdingsHint')}
        </Text>
        <Group justify="center" gap="md" mb="xs">
          <Group gap={4}>
            <Box w={10} h={10} style={{ background: LONG }} />
            <Text size="xs" c="dimmed">
              {t('charts.long')}
            </Text>
          </Group>
          <Group gap={4}>
            <Box w={10} h={10} style={{ background: SHORT }} />
            <Text size="xs" c="dimmed">
              {t('charts.short')}
            </Text>
          </Group>
        </Group>

        <Group gap={0} align="flex-start" wrap="nowrap">
          <Stack gap={0} style={{ width: LABEL_W, flex: '0 0 auto' }}>
            {tickers.map((ticker) => (
              <Text
                key={ticker}
                size="xs"
                c="dimmed"
                ta="right"
                pr={4}
                truncate
                style={{ height: CELL_H, lineHeight: `${CELL_H}px` }}
              >
                {ticker}
              </Text>
            ))}
          </Stack>

          
          <Box style={{ overflowX: 'auto', position: 'relative', flex: 1 }}>
            <svg
              width={width}
              height={height}
              onMouseMove={onMove}
              onMouseLeave={() => setHover(null)}
              style={{ display: 'block' }}
              role="img"
              aria-label={t('charts.holdings')}
            >
              {color.map((rowColors, i) =>
                rowColors.map((v, j) => {
                  if (v === null || Math.abs(v) < 1e-9) return null
                  const opacity = Math.max(MIN_OPACITY, Math.min(1, Math.abs(v)))
                  return (
                    <rect
                      
                      key={`${i}-${j}`}
                      x={j * CELL_W}
                      y={i * CELL_H}
                      width={CELL_W}
                      height={CELL_H}
                      fill={v > 0 ? LONG : SHORT}
                      fillOpacity={opacity}
                    />
                  )
                }),
              )}
            </svg>

            <Box style={{ position: 'relative', height: 14, width }}>
              {dateTicks.map((j) => (
                <Text
                  key={timestamps[j]}
                  c={AXIS}
                  style={{ position: 'absolute', left: j * CELL_W, fontSize: 10 }}
                >
                  {formatDate(timestamps[j])}
                </Text>
              ))}
            </Box>

            {hover !== null && (
              <div
                style={{
                  position: 'absolute',
                  left: Math.min(hover.x + 8, width - 120),
                  top: hover.y + 8,
                  background: 'var(--mantine-color-body)',
                  border: `1px solid ${GRID}`,
                  borderRadius: 4,
                  padding: '4px 6px',
                  fontSize: 11,
                  pointerEvents: 'none',
                  whiteSpace: 'nowrap',
                  zIndex: 10,
                }}
              >
                <div style={{ color: AXIS }}>{formatDate(timestamps[hover.col])}</div>
                <div>
                  {tickers[hover.row]}: {formatValue(raw[hover.row][hover.col] as number)}
                </div>
              </div>
            )}
          </Box>
        </Group>
      </Stack>
    </Paper>
  )
}
