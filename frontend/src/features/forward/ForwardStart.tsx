import { Button, Group, Stack, Text, Title } from '@mantine/core'
import { notifications } from '@mantine/notifications'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useLocation, useNavigate } from 'react-router-dom'
import { useAlphas } from '../../api/alphas'
import { ApiError } from '../../api/errors'
import { DEFAULT_FORWARD_PARAMS, type ForwardParams, useStartForward } from '../../api/forward'
import { AggressivenessSlider } from '../tests/shared/config/AggressivenessSlider'
import { AlphaPicker } from '../tests/shared/config/AlphaPicker'
import { CapitalInput } from '../tests/shared/config/CapitalInput'
import { CapSlider } from '../tests/shared/config/CapSlider'
import { TokenGateModal, useHasTokens } from '../tests/shared/config/TokenGateModal'
import { resolveUniverse, UniversePicker } from '../tests/shared/config/UniversePicker'

export function ForwardStart() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const carried = (useLocation().state as { alphaId?: number } | null)?.alphaId ?? null
  const hasTokens = useHasTokens(true)

  const { data: alphas } = useAlphas()
  const startMut = useStartForward()

  const [alphaId, setAlphaId] = useState<number | null>(carried)
  const [preset, setPreset] = useState('top30_moex')
  const [custom, setCustom] = useState('')
  const [params, setParams] = useState<ForwardParams>(DEFAULT_FORWARD_PARAMS)

  const setParam = <K extends keyof ForwardParams>(key: K, value: ForwardParams[K]) =>
    setParams((p) => ({ ...p, [key]: value }))

  const canStart = alphaId !== null && hasTokens
  const reason =
    alphaId === null ? t('config.needAlpha') : !hasTokens ? t('config.needTokens') : null

  const handleStart = () => {
    if (alphaId === null) return
    startMut.mutate(
      { alpha_id: alphaId, universe: resolveUniverse(preset, custom), params },
      {
        onSuccess: (ft) => navigate(`/tests/forward/${ft.id}`),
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
      <Title order={4}>{t('forward.config.title')}</Title>

      <AlphaPicker alphaId={alphaId} onChange={setAlphaId} />
      <UniversePicker preset={preset} onPreset={setPreset} custom={custom} onCustom={setCustom} />

      <AggressivenessSlider
        value={params.aggressiveness}
        onChange={(v) => setParam('aggressiveness', v)}
      />
      <CapSlider value={params.cap} onChange={(v) => setParam('cap', v)} />
      <CapitalInput value={params.capital} onChange={(v) => setParam('capital', v)} />

      <Group>
        <Button onClick={handleStart} loading={startMut.isPending} disabled={!canStart}>
          {t('forward.start')}
        </Button>
        {!canStart && reason !== null && (
          <Text size="xs" c="dimmed">
            {reason}
          </Text>
        )}
      </Group>

      <TokenGateModal needsSandbox={true} />
    </Stack>
  )
}
