import { Loader, Stack, Text, Title } from '@mantine/core'
import { notifications } from '@mantine/notifications'
import { useTranslation } from 'react-i18next'
import { useReplay, useSummarizeReplay } from '../../api/replays'
import { AiSummary } from '../tests/shared/AiSummary'
import { ChartCarousel } from '../tests/shared/charts/ChartCarousel'
import { HoldingsHeatmap } from '../tests/shared/charts/HoldingsHeatmap'
import { replayHoldingsMatrix } from '../tests/shared/charts/transforms'
import { formatRubles } from '../tests/shared/format'
import { MetricsPanel } from '../tests/shared/MetricsPanel'
import { RungBadge } from '../tests/shared/RungBadge'
import { ReplayConfigSummary } from './ReplayConfigSummary'

export function ReplayResult({ id }: { id: number }) {
  const { t } = useTranslation()
  const { data, isPending, isError } = useReplay(id)
  const summarize = useSummarizeReplay()

  if (isPending) return <Loader />
  if (isError || data === undefined) {
    return <Text c="red">{t('replay.result.error')}</Text>
  }

  const holdings = replayHoldingsMatrix(data.history, data.params.cap)
  const heldNothing = holdings.tickers.length === 0

  return (
    <Stack>
      <div>
        <Title order={4}>{data.name ?? data.formula}</Title>
        <Text size="sm" c="dimmed" ff="monospace">
          {data.formula}
        </Text>
      </div>
      <RungBadge rung="replay" />
      <ReplayConfigSummary replay={data} />
      {heldNothing && (
        <Text size="sm" c="dimmed">
          {t('replay.notWarmed')}
        </Text>
      )}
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
      <HoldingsHeatmap data={holdings} formatValue={formatRubles} />
    </Stack>
  )
}
