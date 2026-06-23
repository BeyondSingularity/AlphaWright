import { Button, Card, Flex, Group, Stack, Text, Title } from '@mantine/core'
import { useState } from 'react'
import { Trans, useTranslation } from 'react-i18next'
import { useNavigate, useParams } from 'react-router-dom'
import { useAlpha } from '../../api/alphas'
import { useMeta } from '../../api/meta'
import type { ValidationState } from '../../api/validate'
import { AlphaInspector } from '../alphas/AlphaInspector'
import { FormulaEditor } from '../editor/FormulaEditor'
import { NlToDslPanel } from '../editor/NlToDslPanel'
import { PreviewPanel } from '../editor/PreviewPanel'
import { ValidationStatus } from '../editor/ValidationStatus'
import { ConfirmDialog } from './ConfirmDialog'
import { EditorSessionContext } from './EditorSessionContext'
import { LibraryRail } from './LibraryRail'
import { useEditorSession } from './useEditorSession'

export function Workbench() {
  const { t } = useTranslation()
  const { data: meta } = useMeta()
  const navigate = useNavigate()
  const { id } = useParams()
  const parsed = id != null ? Number(id) : null
  const routeId = parsed !== null && Number.isInteger(parsed) ? parsed : null
  const boundAlphaQuery = useAlpha(routeId)
  const [validation, setValidation] = useState<ValidationState>({ status: 'empty' })
  const editor = useEditorSession(
    routeId,
    boundAlphaQuery.data ?? null,
    validation.status === 'valid',
    boundAlphaQuery.isError,
  )

  const canLaunch = editor.boundAlpha !== null && editor.state.formula === editor.boundAlpha.formula
  const launch = (path: string) => navigate(path, { state: { alphaId: editor.boundAlpha?.id } })

  const guardActions = [
    { label: t('workbench.guard.discard'), color: 'red', onClick: editor.discardAndProceed },
    { label: t('workbench.guard.save'), onClick: editor.saveAndProceed, disabled: !editor.canSave },
  ]
  const guardMessage = editor.canSave ? (
    t('workbench.guard.message')
  ) : (
    <Trans
      i18nKey={
        editor.saveBlockedReason === 'name'
          ? 'workbench.guard.messageUnsavableName'
          : 'workbench.guard.messageUnsavableFormula'
      }
    />
  )

  return (
    <EditorSessionContext.Provider value={editor}>
      <Flex gap="md" align="flex-start">
        <LibraryRail />

        <Stack flex={1} miw={0}>
          <div>
            <Title order={3}>{t('editor.title')}</Title>
            <Text c="dimmed" size="sm">
              {t('editor.subtitle')}
            </Text>
          </div>

          {meta?.llm_enabled === true && (
            <NlToDslPanel onTranslated={(dsl, prompt) => editor.applyTranslation(dsl, prompt)} />
          )}

          <Card withBorder padding={4}>
            <FormulaEditor
              value={editor.state.formula}
              onChange={editor.setFormula}
              onValidation={setValidation}
            />
          </Card>
          <ValidationStatus state={validation} />

          <Group gap="sm">
            <Button disabled={!canLaunch} onClick={() => launch('/tests/backtests')}>
              {t('editor.runBacktest')}
            </Button>
            <Button
              variant="default"
              disabled={!canLaunch}
              onClick={() => launch('/tests/replays')}
            >
              {t('editor.runReplay')}
            </Button>
            <Button
              variant="default"
              disabled={!canLaunch}
              onClick={() => launch('/tests/forward')}
            >
              {t('editor.startForward')}
            </Button>
            {!canLaunch && (
              <Text size="xs" c="dimmed">
                {t('editor.runHint')}
              </Text>
            )}
          </Group>

          <PreviewPanel formula={editor.state.formula} />
        </Stack>

        <AlphaInspector />
      </Flex>

      <ConfirmDialog
        opened={editor.guardOpen}
        title={t('workbench.guard.title')}
        message={guardMessage}
        cancelLabel={t('workbench.guard.cancel')}
        onClose={editor.cancelGuard}
        actions={guardActions}
      />

      <ConfirmDialog
        opened={editor.deleteTarget !== null}
        title={t('deleteConfirm.title')}
        message={t('deleteConfirm.message')}
        cancelLabel={t('workbench.guard.cancel')}
        onClose={editor.cancelDelete}
        actions={[
          { label: t('deleteConfirm.confirm'), color: 'red', onClick: editor.confirmDelete },
        ]}
      />
    </EditorSessionContext.Provider>
  )
}
