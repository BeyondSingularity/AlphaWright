import {
  Alert,
  Anchor,
  Button,
  Card,
  Center,
  PasswordInput,
  Stack,
  Text,
  TextInput,
  Title,
} from '@mantine/core'
import { useForm } from '@mantine/form'
import { notifications } from '@mantine/notifications'
import { useMutation } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { register } from '../../api/auth'
import { ApiError } from '../../api/errors'
import { useMeta } from '../../api/meta'
import { Logo } from '../../components/Logo'

export function RegisterPage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { data: meta } = useMeta()
  const form = useForm({ initialValues: { username: '', email: '', password: '' } })

  const mutation = useMutation({
    mutationFn: register,
    onSuccess: () => {
      notifications.show({ message: t('auth.register.success'), color: 'green' })
      void navigate('/login')
    },
  })

  if (meta !== undefined && !meta.registration_open) {
    return (
      <Card maw={420} mx="auto" mt="xl" withBorder padding="lg">
        <Alert color="yellow" title={t('auth.register.closed')}>
          {t('auth.register.closedHint')}
        </Alert>
      </Card>
    )
  }

  const errorMessage = mutation.error instanceof ApiError ? mutation.error.message : null

  return (
    <Card maw={420} mx="auto" mt="xl" withBorder padding="lg">
      <form onSubmit={form.onSubmit((values) => mutation.mutate(values))}>
        <Stack>
          <Center>
            <Logo size={44} />
          </Center>
          <Title order={3}>{t('auth.register.title')}</Title>
          <TextInput
            label={t('auth.register.username')}
            required
            {...form.getInputProps('username')}
          />
          <TextInput
            label={t('auth.register.email')}
            type="email"
            required
            {...form.getInputProps('email')}
          />
          <PasswordInput
            label={t('auth.register.password')}
            required
            {...form.getInputProps('password')}
          />
          {errorMessage !== null && (
            <Text c="red" size="sm">
              {errorMessage}
            </Text>
          )}
          <Button type="submit" loading={mutation.isPending}>
            {t('auth.register.submit')}
          </Button>
          <Text size="sm" c="dimmed">
            {t('auth.register.haveAccount')}{' '}
            <Anchor component={Link} to="/login" c="blue.5">
              {t('auth.register.loginLink')}
            </Anchor>
          </Text>
        </Stack>
      </form>
    </Card>
  )
}
