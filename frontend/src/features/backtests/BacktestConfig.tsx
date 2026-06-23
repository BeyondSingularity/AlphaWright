import { Button, Group, NumberInput, Select, Stack, Text, TextInput, Title } from '@mantine/core'
import { notifications } from '@mantine/notifications'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useLocation, useNavigate } from 'react-router-dom'
import { useAlphas } from '../../api/alphas'
import { type BacktestParams, DEFAULT_PARAMS, useRunBacktest } from '../../api/backtests'
import { ApiError } from '../../api/errors'
import { todayIso, yearBeforeYesterdayIso, yesterdayIso } from '../../lib/datetime'
import { AggressivenessSlider } from '../tests/shared/config/AggressivenessSlider'
import { AlphaPicker } from '../tests/shared/config/AlphaPicker'
import { CapitalInput } from '../tests/shared/config/CapitalInput'
import { CapSlider } from '../tests/shared/config/CapSlider'
import { TokenGateModal, useHasTokens } from '../tests/shared/config/TokenGateModal'
import { resolveUniverse, UniversePicker } from '../tests/shared/config/UniversePicker'
import type { BacktestRunState } from './BacktestArea'

const DEFAULT_IMPACT_COEF = 1.0

export function BacktestConfig() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const carried = (useLocation().state as BacktestRunState | null)?.alphaId ?? null
  const hasToken = useHasTokens(false)

  const { data: alphas } = useAlphas()
  const runMut = useRunBacktest()

  const [alphaId, setAlphaId] = useState<number | null>(carried)
  const [preset, setPreset] = useState('top30_moex')
  const [custom, setCustom] = useState('')
  const [start, setStart] = useState(yearBeforeYesterdayIso)
  const [end, setEnd] = useState(yesterdayIso)
  const [params, setParams] = useState<BacktestParams>(DEFAULT_PARAMS)
  const [advancedOpen, setAdvancedOpen] = useState(false)

  const setParam = <K extends keyof BacktestParams>(key: K, value: BacktestParams[K]) =>
    setParams((p) => ({ ...p, [key]: value }))

  const endInFuture = end >= todayIso() // end must be a completed past day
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
        onSuccess: (bt) => navigate(`/tests/backtests/${bt.id}`),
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
      <Title order={4}>{t('backtest.config.title')}</Title>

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

      <Button
        variant="subtle"
        color="gray"
        size="compact-sm"
        onClick={() => setAdvancedOpen((o) => !o)}
      >
        {t('backtest.config.advanced')}
      </Button>
      {advancedOpen && (
        <Stack gap="sm">
          <Select
            label={t('backtest.config.costModel')}
            data={[
              { value: 'proportional', label: t('backtest.config.proportional') },
              { value: 'sqrt_impact', label: t('backtest.config.sqrtImpact') },
            ]}
            value={params.cost_model}
            onChange={(v) => {
              if (v === null) return
              const model = v as BacktestParams['cost_model']
              setParams((p) => ({
                ...p,
                cost_model: model,
                impact_coef:
                  model === 'sqrt_impact' && p.impact_coef === null
                    ? DEFAULT_IMPACT_COEF
                    : p.impact_coef,
              }))
            }}
          />
          <Select
            label={t('config.tariff')}
            data={[
              { value: 'investor', label: t('config.investor') },
              { value: 'trader', label: t('config.trader') },
              { value: 'premium', label: t('config.premium') },
            ]}
            value={params.tariff}
            onChange={(v) => v !== null && setParam('tariff', v as BacktestParams['tariff'])}
          />

          {params.cost_model === 'proportional' && (
            <NumberInput
              label={t('backtest.config.slippage')}
              min={0}
              step={0.0001}
              decimalScale={4}
              value={params.slippage_rate}
              onChange={(v) => setParam('slippage_rate', typeof v === 'number' ? v : 0)}
            />
          )}
          {params.cost_model === 'sqrt_impact' && (
            <>
              <NumberInput
                label={t('backtest.config.impactCoef')}
                min={0}
                step={0.1}
                decimalScale={2}
                value={params.impact_coef ?? undefined}
                onChange={(v) => setParam('impact_coef', typeof v === 'number' ? v : null)}
              />
              <Group grow>
                <CapitalInput value={params.capital} onChange={(v) => setParam('capital', v)} />
                <NumberInput
                  label={t('backtest.config.advWindow')}
                  min={1}
                  step={1}
                  value={params.adv_window}
                  onChange={(v) => setParam('adv_window', typeof v === 'number' ? v : 20)}
                />
              </Group>
            </>
          )}
        </Stack>
      )}

      <Group>
        <Button onClick={handleRun} loading={runMut.isPending} disabled={!canRun}>
          {t('backtest.config.run')}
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
