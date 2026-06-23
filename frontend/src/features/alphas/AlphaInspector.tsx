import { Badge, Button, Group, Paper, Stack, Text, Textarea, TextInput, Title } from '@mantine/core'
import { notifications } from '@mantine/notifications'
import { IconPlus, IconTrash } from '@tabler/icons-react'
import { useTranslation } from 'react-i18next'
import { useLocale } from '../../i18n/useLocale'
import { formatDateTime } from '../../lib/datetime'
import { useSession } from '../workbench/EditorSessionContext'
import { AlphaSummary } from './AlphaSummary'


export function AlphaInspector() {
  const { t } = useTranslation()
  const locale = useLocale()
  const {
    state,
    mode,
    dirty,
    boundAlpha,
    setName,
    setDescription,
    newDraft,
    save,
    canSave,
    saveBlockedReason,
    saving,
    requestDelete,
  } = useSession()

  const fromTemplate = mode === 'template' || (mode === 'draft' && state.template !== null)
  const saveLabel = fromTemplate
    ? t('workbench.inspector.saveAsAlpha')
    : t('workbench.inspector.save')
  const saveEnabled = mode === 'template' ? true : mode === 'bound' ? canSave && dirty : canSave

  const handleSave = () => {
    save().catch(() =>
      notifications.show({ color: 'red', message: t('workbench.inspector.saveFailed') }),
    )
  }

  return (
    <Paper withBorder p="md" flex="0 0 320px">
      <Stack gap="sm">
        <Group justify="space-between">
          <Title order={5}>{t('workbench.inspector.title')}</Title>
          {dirty && (
            <Badge color="orange" variant="light">
              {t('workbench.inspector.unsaved')}
            </Badge>
          )}
        </Group>

        {mode === 'empty' && (
          <Text c="dimmed" size="sm">
            {t('workbench.inspector.empty')}
          </Text>
        )}

        {mode === 'template' && state.template !== null && (
          <Stack gap="xs">
            <Title order={6}>{state.template.name[locale]}</Title>
            <Text size="sm">{state.template.description[locale]}</Text>
            <Text size="xs" c="dimmed">
              {t('workbench.inspector.templateHint')}
            </Text>
          </Stack>
        )}

        {(mode === 'draft' || mode === 'bound') && (
          <Stack gap="xs">
            <TextInput
              label={t('workbench.inspector.name')}
              value={state.name}
              onChange={(event) => setName(event.currentTarget.value)}
            />
            <Textarea
              label={t('workbench.inspector.description')}
              value={state.description}
              onChange={(event) => setDescription(event.currentTarget.value)}
              autosize
              minRows={2}
            />
            {mode === 'draft' && state.template !== null && (
              <Text size="xs" c="dimmed" fs="italic">
                {t('workbench.inspector.ghostLabel')} {state.template.description[locale]}
              </Text>
            )}
            {mode === 'bound' && boundAlpha !== null && (
              <Text size="xs" c="dimmed">
                {t('workbench.inspector.updated')} {formatDateTime(boundAlpha.updated_at)}
              </Text>
            )}
          </Stack>
        )}

        {mode === 'bound' && <AlphaSummary />}

        {mode !== 'empty' && (
          <Stack gap={4}>
            <Group>
              <Button variant="default" leftSection={<IconPlus size={16} />} onClick={newDraft}>
                {t('workbench.inspector.new')}
              </Button>
              <Button onClick={handleSave} loading={saving} disabled={!saveEnabled}>
                {saveLabel}
              </Button>
              {mode === 'bound' && state.boundAlphaId !== null && (
                <Button
                  color="red"
                  variant="light"
                  leftSection={<IconTrash size={16} />}
                  onClick={() => requestDelete(state.boundAlphaId as number)}
                >
                  {t('workbench.inspector.delete')}
                </Button>
              )}
            </Group>
            {!saveEnabled && saveBlockedReason !== null && (
              <Text c="red" size="xs">
                {t(
                  saveBlockedReason === 'name'
                    ? 'workbench.inspector.nameRequired'
                    : 'workbench.inspector.fixFormula',
                )}
              </Text>
            )}
          </Stack>
        )}
      </Stack>
    </Paper>
  )
}
