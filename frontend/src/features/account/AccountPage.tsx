import { Button, Card, Group, Stack, Text, Title } from '@mantine/core'
import { notifications } from '@mantine/notifications'
import { useTranslation } from 'react-i18next'
import { setSandboxToken, setTinvestToken } from '../../api/auth'
import { useAuth } from '../../auth/context'
import { TokenCard } from './TokenCard'

export function AccountPage() {
  const { t } = useTranslation()
  const { user } = useAuth()

  return (
    <Stack maw={560} mx="auto" mt="md">
      <Title order={3}>{t('account.title')}</Title>

      <Card withBorder padding="lg">
        <Stack gap="xs">
          <Group justify="space-between">
            <Text c="dimmed">{t('account.username')}</Text>
            <Text>{user?.username}</Text>
          </Group>
          <Group justify="space-between">
            <Text c="dimmed">{t('account.email')}</Text>
            <Text>{user?.email}</Text>
          </Group>
        </Stack>
      </Card>

      <TokenCard
        title={t('account.tinvest.title')}
        description={t('account.tinvest.description')}
        isSet={user?.has_tinvest_token ?? false}
        save={setTinvestToken}
      />
      <TokenCard
        title={t('account.sandbox.title')}
        description={t('account.sandbox.description')}
        isSet={user?.has_sandbox_token ?? false}
        save={setSandboxToken}
      />

      <Card withBorder padding="lg">
        <Stack gap="md">
          <Stack gap={4}>
            <Title order={5}>{t('account.plugins.title')}</Title>
            <Text size="sm" c="dimmed">
              {t('account.plugins.description')}
            </Text>
          </Stack>
          <Button
            w="fit-content"
            onClick={() => notifications.show({ message: t('account.plugins.comingSoon') })}
          >
            {t('account.plugins.upload')}
          </Button>
        </Stack>
      </Card>
    </Stack>
  )
}
