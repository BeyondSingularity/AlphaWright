import { Button, Group, Select, Stack, Text, TextInput, Title } from '@mantine/core'
import { notifications } from '@mantine/notifications'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useLocation, useNavigate } from 'react-router-dom'
import { useAlphas } from '../../api/alphas'
import { ApiError } from '../../api/errors'
import { DEFAULT_REPLAY_PARAMS, type ReplayParams, useRunReplay } from '../../api/replays'
import { todayIso, yearBeforeYesterdayIso, yesterdayIso } from '../../lib/datetime'
import { AggressivenessSlider } from '../tests/shared/config/AggressivenessSlider'
import { AlphaPicker } from '../tests/shared/config/AlphaPicker'
import { CapitalInput } from '../tests/shared/config/CapitalInput'
import { CapSlider } from '../tests/shared/config/CapSlider'
import { TokenGateModal, useHasTokens } from '../tests/shared/config/TokenGateModal'
import { resolveUniverse, UniversePicker } from '../tests/shared/config/UniversePicker'

export function ReplayConfig() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const carried = (useLocation().state as { alphaId?: number } | null)?.alphaId ?? null
  const hasToken = useHasTokens(false)

  const { data: alphas } = useAlphas()
  const runMut = useRunReplay()

  const [alphaId, setAlphaId] = useState<number | null>(carried)
  const [preset, setPreset] = useState('top30_moex')
  const [custom, setCustom] = useState('')
  const [start, setStart] = useState(yearBeforeYesterdayIso)
  const [end, setEnd] = useState(yesterdayIso)
  const [params, setParams] = useState<ReplayParams>(DEFAULT_REPLAY_PARAMS)

  const setParam = <K extends keyof ReplayParams>(key: K, value: ReplayParams[K]) =>
    setParams((p) => ({ ...p, [key]: value }))

  const endInFuture = end >= todayIso() 
  const startAfterEnd = start > end
  const endError = endInFuture
    ? t('config.endFutureError')
    : startAfterEnd
      ? t('config.dateError')
      : undefined
  const canRun = alphaId !== null && hasToken && !endInFuture && !startAfterEnd
  const reason = alphaId === null ? t('config.needAlpha') : !hasToken ? t('config.needToken') : null

  const handleRun = () => {
    if (alphaId === null) return
    runMut.mutate(
      { alpha_id: alphaId, universe: resolveUniverse(preset, custom), start, end, params },
      {
        onSuccess: (rp) => navigate(`/tests/replays/${rp.id}`),
        onError: (err) =>
          notifications.show({
            color: 'red',
            message: err instanceof ApiError ? err.message : t('config.runError'),
          }),
      },
    )
  }

  if (alphas !== undefined && alphas.length === 0) {
    return <Text c="dimmed">{t('config.noAlphas')}</Text>
  }

  return (
    <Stack maw={620}>
      <Title order={4}>{t('replay.config.title')}</Title>

      <AlphaPicker alphaId={alphaId} onChange={setAlphaId} />
      <UniversePicker preset={preset} onPreset={setPreset} custom={custom} onCustom={setCustom} />

      <Group grow>
        <TextInput
          type="date"
          label={t('config.start')}
          value={start}
          onChange={(e) => setStart(e.currentTarget.value)}
        />
        <TextInput
          type="date"
          label={t('config.end')}
          value={end}
          onChange={(e) => setEnd(e.currentTarget.value)}
          error={endError}
        />
      </Group>

      <AggressivenessSlider
        value={params.aggressiveness}
        onChange={(v) => setParam('aggressiveness', v)}
      />
      <CapSlider value={params.cap} onChange={(v) => setParam('cap', v)} />

      <Group grow>
        <CapitalInput value={params.capital} onChange={(v) => setParam('capital', v)} />
        <Select
          label={t('config.tariff')}
          data={[
            { value: 'investor', label: t('config.investor') },
            { value: 'trader', label: t('config.trader') },
            { value: 'premium', label: t('config.premium') },
          ]}
          value={params.tariff}
          onChange={(v) => v !== null && setParam('tariff', v as ReplayParams['tariff'])}
        />
      </Group>

      <Group>
        <Button onClick={handleRun} loading={runMut.isPending} disabled={!canRun}>
          {t('replay.config.run')}
        </Button>
        {!canRun && reason !== null && (
          <Text size="xs" c="dimmed">
            {reason}
          </Text>
        )}
      </Group>

      <TokenGateModal needsSandbox={false} />
    </Stack>
  )
}
