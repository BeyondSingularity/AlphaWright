import { Slider, Text } from '@mantine/core'
import { useTranslation } from 'react-i18next'

export function AggressivenessSlider({
  value,
  onChange,
}: {
  value: number
  onChange: (value: number) => void
}) {
  const { t } = useTranslation()
  return (
    <div>
      <Text size="sm" fw={500}>
        {t('config.aggressiveness')}: {value.toFixed(2)}
      </Text>
      <Slider
        min={0}
        max={1}
        step={0.05}
        value={value}
        onChange={onChange}
        marks={[
          { value: 0, label: '0' },
          { value: 0.5, label: '0.5' },
          { value: 1, label: '1' },
        ]}
      />
    </div>
  )
}
