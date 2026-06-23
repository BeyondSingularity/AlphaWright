import { Loader, Stack, Text, Title } from '@mantine/core'
import { notifications } from '@mantine/notifications'
import { useTranslation } from 'react-i18next'
import { useBacktest, useSummarizeBacktest } from '../../api/backtests'
import { AiSummary } from '../tests/shared/AiSummary'
import { ChartCarousel } from '../tests/shared/charts/ChartCarousel'
import { HoldingsHeatmap } from '../tests/shared/charts/HoldingsHeatmap'
import { backtestHoldingsMatrix } from '../tests/shared/charts/transforms'
import { formatPercent } from '../tests/shared/format'
import { MetricsPanel } from '../tests/shared/MetricsPanel'
import { RungBadge } from '../tests/shared/RungBadge'
import { BacktestConfigSummary } from './BacktestConfigSummary'

export function BacktestResult({ id }: { id: number }) {
  const { t } = useTranslation()
  const { data, isPending, isError } = useBacktest(id)
  const summarize = useSummarizeBacktest()

  if (isPending) return <Loader />
  if (isError || data === undefined) {
    return <Text c="red">{t('backtest.result.error')}</Text>
  }

  return (
    <Stack>
      <div>
        <Title order={4}>{data.name ?? data.formula}</Title>
        <Text size="sm" c="dimmed" ff="monospace">
          {data.formula}
        </Text>
      </div>
      <RungBadge rung="backtest" />
      <BacktestConfigSummary backtest={data} />
      <MetricsPanel metrics={data.metrics} />
      <AiSummary
        aiSummary={data.ai_summary}
        isPending={summarize.isPending}
        onGenerate={(lang) =>
          summarize.mutate(
            { id, lang },
            { onError: () => notifications.show({ color: 'red', message: t('summary.error') }) },
          )
        }
      />
      <ChartCarousel history={data.history} />
      <HoldingsHeatmap
        data={backtestHoldingsMatrix(data.history, data.params.cap)}
        formatValue={formatPercent}
      />
    </Stack>
  )
}
