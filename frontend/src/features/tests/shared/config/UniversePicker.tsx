import { Select, Stack, Textarea } from '@mantine/core'
import { useTranslation } from 'react-i18next'
import { useUniverses } from '../../../../api/instruments'
import { formatUniverse } from '../format'

export function UniversePicker({
  preset,
  onPreset,
  custom,
  onCustom,
}: {
  preset: string
  onPreset: (name: string) => void
  custom: string
  onCustom: (value: string) => void
}) {
  const { t } = useTranslation()
  const { data: universes } = useUniverses()

  return (
    <Stack gap="sm">
      <Select
        label={t('config.universe')}
        data={(universes ?? []).map((u) => ({ value: u.name, label: formatUniverse(u.name) }))}
        value={preset}
        onChange={(v) => v !== null && onPreset(v)}
      />
      <Textarea
        label={t('config.customUniverse')}
        description={t('config.customUniverseHint')}
        value={custom}
        onChange={(e) => onCustom(e.currentTarget.value)}
        autosize
        minRows={1}
      />
    </Stack>
  )
}

export function resolveUniverse(preset: string, custom: string): string | string[] {
  const tickers = custom.trim() !== '' ? custom.split(/[\s,]+/).filter(Boolean) : null
  return tickers ?? preset
}
