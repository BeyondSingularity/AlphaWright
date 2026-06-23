import { NumberInput } from '@mantine/core'
import { useTranslation } from 'react-i18next'

export function CapitalInput({
  value,
  onChange,
}: {
  value: number
  onChange: (value: number) => void
}) {
  const { t } = useTranslation()
  return (
    <NumberInput
      label={t('config.capital')}
      min={100000}
      step={100000}
      thousandSeparator=" "
      value={value}
      onChange={(v) => onChange(typeof v === 'number' ? v : value)}
    />
  )
}
