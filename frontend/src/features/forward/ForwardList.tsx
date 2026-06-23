import { Badge, Box, Button, Group, Paper, Stack, Text, UnstyledButton } from '@mantine/core'
import { IconPlus } from '@tabler/icons-react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useParams } from 'react-router-dom'
import { useForwardTests } from '../../api/forward'
import { formatDate } from '../../lib/datetime'

export function ForwardList() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { id } = useParams()
  const activeId = id != null ? Number(id) : null
  const { data, isPending, isError } = useForwardTests()

  return (
    <Paper withBorder p="md" flex="0 0 260px">
      <Stack gap="sm">
        <Button
          leftSection={<IconPlus size={16} />}
          variant="light"
          onClick={() => navigate('/tests/forward')}
        >
          {t('forward.new')}
        </Button>

        {isPending && (
          <Text c="dimmed" size="sm">
            {t('common.loading')}
          </Text>
        )}
        {isError && (
          <Text c="red" size="sm">
            {t('forward.listError')}
          </Text>
        )}
        {data?.length === 0 && (
          <Text c="dimmed" size="sm">
            {t('forward.empty')}
          </Text>
        )}

        <Stack gap={4}>
          {data?.map((ft) => {
            const active = ft.id === activeId
            return (
              <UnstyledButton key={ft.id} onClick={() => navigate(`/tests/forward/${ft.id}`)}>
                <Box
                  px="xs"
                  py={4}
                  style={{ borderRadius: 'var(--mantine-radius-sm)' }}
                  bg={active ? 'var(--mantine-primary-color-light)' : undefined}
                >
                  <Text size="sm" fw={active ? 600 : 400} truncate>
                    {ft.name ?? ft.formula}
                  </Text>
                  <Group gap="xs" wrap="nowrap" mt={2}>
                    <Badge
                      size="xs"
                      color={ft.is_running ? 'green' : 'gray'}
                      variant="light"
                      style={{ flexShrink: 0 }}
                    >
                      {t(ft.is_running ? 'forward.running' : 'forward.paused')}
                    </Badge>
                    <Text size="xs" c="dimmed" truncate>
                      {ft.last_execution_date !== null
                        ? formatDate(ft.last_execution_date)
                        : t('forward.awaitingShort')}
                    </Text>
                  </Group>
                </Box>
              </UnstyledButton>
            )
          })}
        </Stack>
      </Stack>
    </Paper>
  )
}
