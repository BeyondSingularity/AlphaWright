import { ActionIcon, Box, Button, Group, Paper, Stack, Text, UnstyledButton } from '@mantine/core'
import { IconPlus, IconTrash } from '@tabler/icons-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useParams } from 'react-router-dom'
import { useDeleteReplay, useReplays } from '../../api/replays'
import { formatDateTime } from '../../lib/datetime'
import { formatPercent } from '../tests/shared/format'
import { ConfirmDialog } from '../workbench/ConfirmDialog'

export function ReplayHistory() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { id } = useParams()
  const activeId = id != null ? Number(id) : null
  const { data, isPending, isError } = useReplays()
  const deleteMut = useDeleteReplay()
  const [deleteTarget, setDeleteTarget] = useState<number | null>(null)

  const confirmDelete = () => {
    const target = deleteTarget
    setDeleteTarget(null)
    if (target === null) return
    deleteMut.mutate(target, {
      onSuccess: () => {
        if (activeId === target) navigate('/tests/replays')
      },
    })
  }

  return (
    <Paper withBorder p="md" flex="0 0 260px">
      <Stack gap="sm">
        <Button
          leftSection={<IconPlus size={16} />}
          variant="light"
          onClick={() => navigate('/tests/replays')}
        >
          {t('replay.new')}
        </Button>

        {isPending && (
          <Text c="dimmed" size="sm">
            {t('common.loading')}
          </Text>
        )}
        {isError && (
          <Text c="red" size="sm">
            {t('replay.listError')}
          </Text>
        )}
        {data?.length === 0 && (
          <Text c="dimmed" size="sm">
            {t('replay.empty')}
          </Text>
        )}

        <Stack gap={4}>
          {data?.map((rp) => {
            const active = rp.id === activeId
            return (
              <Box
                key={rp.id}
                px="xs"
                py={4}
                style={{ borderRadius: 'var(--mantine-radius-sm)' }}
                bg={active ? 'var(--mantine-primary-color-light)' : undefined}
              >
                <Group justify="space-between" wrap="nowrap" gap="xs">
                  <UnstyledButton
                    onClick={() => navigate(`/tests/replays/${rp.id}`)}
                    style={{ flex: 1, minWidth: 0 }}
                  >
                    <Text size="sm" fw={active ? 600 : 400} truncate>
                      {rp.name ?? rp.formula}
                    </Text>
                    <Text size="xs" c="dimmed" truncate>
                      {formatPercent(rp.metrics.total_return)} · {formatDateTime(rp.created_at)}
                    </Text>
                  </UnstyledButton>
                  <ActionIcon
                    variant="subtle"
                    color="red"
                    size="sm"
                    onClick={() => setDeleteTarget(rp.id)}
                    aria-label={t('replay.delete')}
                  >
                    <IconTrash size={15} />
                  </ActionIcon>
                </Group>
              </Box>
            )
          })}
        </Stack>
      </Stack>

      <ConfirmDialog
        opened={deleteTarget !== null}
        title={t('replay.deleteConfirm.title')}
        message={t('replay.deleteConfirm.message')}
        cancelLabel={t('workbench.guard.cancel')}
        onClose={() => setDeleteTarget(null)}
        actions={[
          { label: t('replay.deleteConfirm.confirm'), color: 'red', onClick: confirmDelete },
        ]}
      />
    </Paper>
  )
}
