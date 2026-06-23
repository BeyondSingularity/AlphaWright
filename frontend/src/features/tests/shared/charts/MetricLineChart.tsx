import { Text } from '@mantine/core'
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { formatDate } from '../../../../lib/datetime'
import { formatPercent } from '../format'
import type { Point } from './transforms'

const AXIS = 'var(--mantine-color-dimmed)'
const GRID = 'var(--mantine-color-default-border)'

export function MetricLineChart({
  title,
  data,
  color,
}: {
  title: string
  data: Point[]
  color: string
}) {
  return (
    <div>
      <Text fw={500} size="sm" ta="center" mb="xs">
        {title}
      </Text>
      <ResponsiveContainer width="100%" height={260}>
        <LineChart data={data} margin={{ top: 5, right: 12, bottom: 0, left: 0 }}>
          <CartesianGrid stroke={GRID} vertical={false} />
          <XAxis
            dataKey="t"
            tickFormatter={formatDate}
            minTickGap={50}
            tick={{ fill: AXIS, fontSize: 11 }}
            stroke={GRID}
          />
          <YAxis
            tickFormatter={(v) => formatPercent(v as number)}
            width={64}
            tick={{ fill: AXIS, fontSize: 11 }}
            stroke={GRID}
          />
          <Tooltip
            labelFormatter={(label) => formatDate(String(label))}
            formatter={(value) => [formatPercent(value as number), title]}
            contentStyle={{
              background: 'var(--mantine-color-body)',
              border: `1px solid ${GRID}`,
              borderRadius: 4,
              fontSize: 12,
            }}
          />
          <Line
            type="monotone"
            dataKey="value"
            stroke={color}
            dot={false}
            connectNulls={false}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
