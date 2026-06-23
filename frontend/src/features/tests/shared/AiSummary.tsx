import { Badge, Button, Group, Stack, Text } from '@mantine/core'
import { useTranslation } from 'react-i18next'
import { useMeta } from '../../../api/meta'
import { useLocale } from '../../../i18n/useLocale'

export function AiSummary({
  aiSummary,
  isPending,
  onGenerate,
}: {
  aiSummary: Record<string, string>
  isPending: boolean
  onGenerate: (lang: string) => void
}) {
  const { t } = useTranslation()
  const locale = useLocale()
  const { data: meta } = useMeta()

  if (meta?.llm_enabled !== true) return null

  const text = aiSummary[locale] ?? ''
  const hasSummary = text !== ''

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
      {hasSummary && <Text size="sm">{text}</Text>}
      <Group gap="xs">
        <Button
          size="compact-sm"
          variant="default"
          onClick={() => onGenerate(locale)}
          loading={isPending}
        >
          {hasSummary ? t('summary.regenerate') : t('summary.generate')}
        </Button>
      </Group>
    </Stack>
  )
}
