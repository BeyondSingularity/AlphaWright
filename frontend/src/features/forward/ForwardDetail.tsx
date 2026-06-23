import { Badge, Button, Group, Loader, Paper, Stack, Text, Title } from '@mantine/core'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import {
  useDeleteForward,
  useForwardHistory,
  useForwardTest,
  useResumeForward,
  useStopForward,
} from '../../api/forward'
import { formatDate } from '../../lib/datetime'
import { MetricLineChart } from '../tests/shared/charts/MetricLineChart'
import { formatPercent, formatRubles, formatUniverse } from '../tests/shared/format'
import { RungBadge } from '../tests/shared/RungBadge'
import { ConfirmDialog } from '../workbench/ConfirmDialog'
import { ForwardHoldingsTable } from './ForwardHoldingsTable'
import { forwardEquitySeries } from './transforms'

export function ForwardDetail({ id }: { id: number }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { data: test, isPending, isError } = useForwardTest(id)
  const { data: history } = useForwardHistory(id)
  const stopMut = useStopForward()
  const resumeMut = useResumeForward()
  const deleteMut = useDeleteForward()
  const [confirmDelete, setConfirmDelete] = useState(false)

  if (isPending) return <Loader />
  if (isError || test === undefined) {
    return <Text c="red">{t('forward.result.error')}</Text>
  }

  const points = history ?? []
  const latest = points.length > 0 ? points[points.length - 1] : null
  const ret =
    latest !== null && test.params.capital > 0
      ? latest.portfolio_value / test.params.capital - 1
      : null

  return (
    <Stack>
      <div>
        <Title order={4}>{test.name ?? test.formula}</Title>
        <Text size="sm" c="dimmed" ff="monospace">
          {test.formula}
        </Text>
      </div>

      <Group gap="xs">
        <RungBadge rung="forward" />
        <Badge color={test.is_running ? 'green' : 'gray'} variant="light">
          {t(test.is_running ? 'forward.running' : 'forward.paused')}
        </Badge>
      </Group>

      <Paper withBorder p="sm">
        <Group gap="md" wrap="wrap">
          <Text size="sm">
            <Text span c="dimmed">
              {t('forward.lastExecution')}:
            </Text>{' '}
            {test.last_execution_date !== null ? formatDate(test.last_execution_date) : '—'}
          </Text>
          <Text size="sm">
            <Text span c="dimmed">
              {t('forward.created')}:
            </Text>{' '}
            {formatDate(test.created_at)}
          </Text>
          <Text size="sm">
            <Text span c="dimmed">
              {t('config.universe')}:
            </Text>{' '}
            {formatUniverse(test.universe)}
          </Text>
        </Group>
      </Paper>

      <Group>
        {test.is_running ? (
          <Button variant="light" loading={stopMut.isPending} onClick={() => stopMut.mutate(id)}>
            {t('forward.pause')}
          </Button>
        ) : (
          <Button
            variant="light"
            loading={resumeMut.isPending}
            onClick={() => resumeMut.mutate(id)}
          >
            {t('forward.resume')}
          </Button>
        )}
        <Button variant="subtle" color="red" onClick={() => setConfirmDelete(true)}>
          {t('forward.delete')}
        </Button>
      </Group>

      {latest !== null ? (
        <Text size="lg" fw={600}>
          {t('forward.value')}: {formatRubles(latest.portfolio_value)}{' '}
          <Text span c={ret !== null && ret >= 0 ? 'teal' : 'red'} fw={500}>
            ({formatPercent(ret)})
          </Text>
        </Text>
      ) : (
        <Text c="dimmed">{t('forward.awaiting')}</Text>
      )}

      {points.length >= 2 && (
        <Paper withBorder p="md">
          <MetricLineChart
            title={t('charts.equity')}
            data={forwardEquitySeries(points)}
            color="var(--mantine-color-teal-6)"
          />
        </Paper>
      )}

      {latest !== null && (
        <ForwardHoldingsTable
          positions={latest.positions}
          portfolioValue={latest.portfolio_value}
        />
      )}

      <ConfirmDialog
        opened={confirmDelete}
        title={t('forward.deleteConfirm.title')}
        message={t('forward.deleteConfirm.message')}
        cancelLabel={t('workbench.guard.cancel')}
        onClose={() => setConfirmDelete(false)}
        actions={[
          {
            label: t('forward.deleteConfirm.confirm'),
            color: 'red',
            onClick: () => {
              setConfirmDelete(false)
              deleteMut.mutate(id, { onSuccess: () => navigate('/tests/forward') })
            },
          },
        ]}
      />
    </Stack>
  )
}
