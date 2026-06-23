import { Group, Paper, Text } from '@mantine/core'
import { useTranslation } from 'react-i18next'
import type { BacktestSummary } from '../../api/backtests'
import { formatDate } from '../../lib/datetime'
import { formatUniverse } from '../tests/shared/format'

export function BacktestConfigSummary({ backtest }: { backtest: BacktestSummary }) {
  const { t } = useTranslation()
  const p = backtest.params

  const items: [string, string][] = [
    [t('config.universe'), formatUniverse(backtest.universe)],
    [
      t('backtest.result.period'),
      `${formatDate(backtest.period_start)} – ${formatDate(backtest.period_end)}`,
    ],
    [t('config.aggressiveness'), p.aggressiveness.toFixed(2)],
    [t('config.cap'), p.cap !== null ? `${(p.cap * 100).toFixed(0)}%` : '—'],
    [
      t('backtest.config.costModel'),
      t(`backtest.config.${p.cost_model === 'sqrt_impact' ? 'sqrtImpact' : 'proportional'}`),
    ],
    [t('config.tariff'), t(`config.${p.tariff}`)],
  ]
  if (p.cost_model === 'proportional' && p.slippage_rate > 0) {
    items.push([t('backtest.config.slippage'), String(p.slippage_rate)])
  }
  if (p.cost_model === 'sqrt_impact') {
    items.push([
      t('backtest.config.impactCoef'),
      p.impact_coef !== null ? String(p.impact_coef) : '—',
    ])
    items.push([t('config.capital'), p.capital.toLocaleString()])
    items.push([t('backtest.config.advWindow'), String(p.adv_window)])
  }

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
