import { Badge, Button, Card, Group, PasswordInput, Stack, Text, Title } from '@mantine/core'
import { useForm } from '@mantine/form'
import { notifications } from '@mantine/notifications'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { ApiError } from '../../api/errors'
import type { User } from '../../api/types'

interface TokenCardProps {
  title: string
  description: string
  isSet: boolean
  save: (token: string) => Promise<User>
}

export function TokenCard({ title, description, isSet, save }: TokenCardProps) {
  const { t } = useTranslation()
  const queryClient = useQueryClient()
  const form = useForm({ initialValues: { token: '' } })

  const mutation = useMutation({
    mutationFn: save,
    onSuccess: (updated) => {
      queryClient.setQueryData(['me'], updated)
      form.reset()
      notifications.show({ message: t('account.token.saved'), color: 'green' })
    },
  })

  const errorMessage = mutation.error instanceof ApiError ? mutation.error.message : null

  return (
    <Card withBorder padding="lg">
      <Stack>
        <Group justify="space-between">
          <Title order={5}>{title}</Title>
          <Badge color={isSet ? 'green' : 'gray'}>
            {isSet ? t('account.token.isSet') : t('account.token.notSet')}
          </Badge>
        </Group>
        <Text size="sm" c="dimmed">
          {description}
        </Text>
        <form onSubmit={form.onSubmit((values) => mutation.mutate(values.token))}>
          <Stack>
            <PasswordInput
              label={t('account.token.label')}
              placeholder={t('account.token.placeholder')}
              required
              {...form.getInputProps('token')}
            />
            {errorMessage !== null && (
              <Text c="red" size="sm">
                {errorMessage}
              </Text>
            )}
            <Button type="submit" loading={mutation.isPending} w="fit-content">
              {t('account.token.submit')}
            </Button>
          </Stack>
        </form>
      </Stack>
    </Card>
  )
}
