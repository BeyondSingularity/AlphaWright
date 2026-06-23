import { useTranslation } from 'react-i18next'
import type { Locale } from './index'

export function useLocale(): Locale {
  const { i18n } = useTranslation()
  return i18n.resolvedLanguage === 'en' ? 'en' : 'ru'
}
