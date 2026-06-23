import { ActionIcon, Box, Button, Group, Paper, Stack, Text, UnstyledButton } from '@mantine/core'
import { IconPlus, IconTrash } from '@tabler/icons-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useParams } from 'react-router-dom'
import { useBacktests, useDeleteBacktest } from '../../api/backtests'
import { formatDateTime } from '../../lib/datetime'
import { formatPercent } from '../tests/shared/format'
import { ConfirmDialog } from '../workbench/ConfirmDialog'

export function BacktestHistory() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { id } = useParams()
  const activeId = id != null ? Number(id) : null
  const { data, isPending, isError } = useBacktests()
  const deleteMut = useDeleteBacktest()
  const [deleteTarget, setDeleteTarget] = useState<number | null>(null)

  const confirmDelete = () => {
    const target = deleteTarget
    setDeleteTarget(null)
    if (target === null) return
    deleteMut.mutate(target, {
      onSuccess: () => {
        if (activeId === target) navigate('/tests/backtests')
      },
    })
  }

  return (
    <Paper withBorder p="md" flex="0 0 260px">
      <Stack gap="sm">
        <Button
          leftSection={<IconPlus size={16} />}
          variant="light"
          onClick={() => navigate('/tests/backtests')}
        >
          {t('backtest.new')}
        </Button>

        {isPending && (
          <Text c="dimmed" size="sm">
            {t('common.loading')}
          </Text>
        )}
        {isError && (
          <Text c="red" size="sm">
            {t('backtest.listError')}
          </Text>
        )}
        {data?.length === 0 && (
          <Text c="dimmed" size="sm">
            {t('backtest.empty')}
          </Text>
        )}

        <Stack gap={4}>
          {data?.map((bt) => {
            const active = bt.id === activeId
            return (
              <Box
                key={bt.id}
                px="xs"
                py={4}
                style={{ borderRadius: 'var(--mantine-radius-sm)' }}
                bg={active ? 'var(--mantine-primary-color-light)' : undefined}
              >
                <Group justify="space-between" wrap="nowrap" gap="xs">
                  <UnstyledButton
                    onClick={() => navigate(`/tests/backtests/${bt.id}`)}
                    style={{ flex: 1, minWidth: 0 }}
                  >
                    <Text size="sm" fw={active ? 600 : 400} truncate>
                      {bt.name ?? bt.formula}
                    </Text>
                    <Text size="xs" c="dimmed" truncate>
                      {formatPercent(bt.metrics.total_return)} · {formatDateTime(bt.created_at)}
                    </Text>
                  </UnstyledButton>
                  <ActionIcon
                    variant="subtle"
                    color="red"
                    size="sm"
                    onClick={() => setDeleteTarget(bt.id)}
                    aria-label={t('backtest.delete')}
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
        title={t('backtest.deleteConfirm.title')}
        message={t('backtest.deleteConfirm.message')}
        cancelLabel={t('workbench.guard.cancel')}
        onClose={() => setDeleteTarget(null)}
        actions={[
          { label: t('backtest.deleteConfirm.confirm'), color: 'red', onClick: confirmDelete },
        ]}
      />
    </Paper>
  )
}
