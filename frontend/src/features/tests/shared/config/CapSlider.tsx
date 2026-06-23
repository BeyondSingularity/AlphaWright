import { Slider, Text } from '@mantine/core'
import { useTranslation } from 'react-i18next'

export function CapSlider({
  value,
  onChange,
}: {
  value: number | null
  onChange: (value: number) => void
}) {
  const { t } = useTranslation()
  return (
    <div>
      <Text size="sm" fw={500}>
        {t('config.cap')}: {((value ?? 0) * 100).toFixed(0)}%
      </Text>
      <Slider
        min={0.01}
        max={1}
        step={0.01}
        value={value ?? 0.1}
        onChange={onChange}
        label={(v) => `${(v * 100).toFixed(0)}%`}
      />
    </div>
  )
}
