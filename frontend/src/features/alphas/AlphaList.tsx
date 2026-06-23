import { ActionIcon, Box, Group, Stack, Text, UnstyledButton } from '@mantine/core'
import { IconTrash } from '@tabler/icons-react'
import { useTranslation } from 'react-i18next'
import { useAlphas } from '../../api/alphas'
import { useSession } from '../workbench/EditorSessionContext'

export function AlphaList() {
  const { t } = useTranslation()
  const { data, isPending, isError } = useAlphas()
  const { state, dirty, openAlpha, requestDelete } = useSession()

  if (isPending) {
    return (
      <Text c="dimmed" size="sm">
        {t('common.loading')}
      </Text>
    )
  }
  if (isError) {
    return (
      <Text c="red" size="sm">
        {t('alphas.error')}
      </Text>
    )
  }
  if (data.length === 0) {
    return (
      <Text c="dimmed" size="sm">
        {t('alphas.empty')}
      </Text>
    )
  }

  return (
    <Stack gap={4}>
      {data.map((alpha) => {
        const active = state.boundAlphaId === alpha.id
        return (
          <Box
            key={alpha.id}
            px="xs"
            py={4}
            style={{ borderRadius: 'var(--mantine-radius-sm)' }}
            bg={active ? 'var(--mantine-primary-color-light)' : undefined}
          >
            <Group justify="space-between" wrap="nowrap" gap="xs">
              <UnstyledButton onClick={() => openAlpha(alpha)} style={{ flex: 1, minWidth: 0 }}>
                <Text size="sm" fw={active ? 600 : 400} truncate>
                  {alpha.name}
                  {active && dirty ? ' *' : ''}
                </Text>
              </UnstyledButton>
              <ActionIcon
                variant="subtle"
                color="red"
                size="sm"
                onClick={() => requestDelete(alpha.id)}
                aria-label={t('alphas.delete')}
              >
                <IconTrash size={15} />
              </ActionIcon>
            </Group>
          </Box>
        )
      })}
    </Stack>
  )
}
