import { SegmentedControl } from '@mantine/core'
import { useTranslation } from 'react-i18next'

export function LanguageSwitch() {
  const { i18n } = useTranslation()
  return (
    <SegmentedControl
      size="xs"
      value={i18n.resolvedLanguage ?? 'ru'}
      onChange={(value) => void i18n.changeLanguage(value)}
      data={[
        { label: 'RU', value: 'ru' },
        { label: 'EN', value: 'en' },
      ]}
    />
  )
}
