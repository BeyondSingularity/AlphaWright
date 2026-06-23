import { Badge, Button, Group, Stack, Text } from '@mantine/core'
import { notifications } from '@mantine/notifications'
import { useTranslation } from 'react-i18next'
import { useSummarizeAlpha } from '../../api/alphas'
import { useMeta } from '../../api/meta'
import { useLocale } from '../../i18n/useLocale'
import { useSession } from '../workbench/EditorSessionContext'

export function AlphaSummary() {
  const { t } = useTranslation()
  const locale = useLocale()
  const { data: meta } = useMeta()
  const { state, boundAlpha } = useSession()
  const summarize = useSummarizeAlpha()

  if (boundAlpha === null || meta?.llm_enabled !== true) return null

  const text = boundAlpha.ai_summary[locale] ?? ''
  const hasSummary = text !== ''
  const formulaChanged = state.formula !== boundAlpha.formula

  const handleGenerate = () => {
    summarize.mutate(
      { id: boundAlpha.id, lang: locale },
      { onError: () => notifications.show({ color: 'red', message: t('summary.error') }) },
    )
  }

  return (
    <Stack gap={4}>
      <Group gap="xs">
        <Text size="xs" fw={600} tt="uppercase" c="dimmed">
          {t('summary.title')}
        </Text>
        <Badge size="xs" color="grape" variant="light">
          {t('summary.ai')}
        </Badge>
      </Group>

      {hasSummary && (
        <Text
          size="sm"
          c={formulaChanged ? 'dimmed' : undefined}
          fs={formulaChanged ? 'italic' : undefined}
        >
          {text}
        </Text>
      )}

      <Group gap="xs">
        <Button
          size="compact-sm"
          variant="default"
          onClick={handleGenerate}
          loading={summarize.isPending}
          disabled={formulaChanged}
        >
          {hasSummary ? t('summary.regenerate') : t('summary.generate')}
        </Button>
      </Group>

      {formulaChanged && (
        <Text size="xs" c="dimmed">
          {t('summary.changedHint')}
        </Text>
      )}
    </Stack>
  )
}
