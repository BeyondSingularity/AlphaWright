import { Badge, Code, Group, Text } from '@mantine/core'
import { useTranslation } from 'react-i18next'
import type { ValidationState } from '../../api/validate'

export function ValidationStatus({ state }: { state: ValidationState }) {
  const { t } = useTranslation()

  if (state.status === 'empty') {
    return (
      <Text c="dimmed" size="sm">
        {t('editor.status.empty')}
      </Text>
    )
  }
  if (state.status === 'valid') {
    return (
      <Group gap="xs">
        <Badge color="green">{t('editor.status.valid')}</Badge>
        <Code>{state.type}</Code>
      </Group>
    )
  }
  const where =
    state.line !== null && state.column !== null ? ` (${state.line}:${state.column})` : ''
  return (
    <Group gap="xs" wrap="nowrap" align="flex-start">
      <Badge color="red">{t('editor.status.invalid')}</Badge>
      <Text c="red" size="sm">
        {state.message}
        {where}
      </Text>
    </Group>
  )
}
