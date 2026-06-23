import {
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
import { useMutation } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { login } from '../../api/auth'
import { ApiError } from '../../api/errors'
import { useAuth } from '../../auth/context'
import { Logo } from '../../components/Logo'

export function LoginPage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const auth = useAuth()
  const form = useForm({ initialValues: { email: '', password: '' } })

  const mutation = useMutation({
    mutationFn: login,
    onSuccess: (token) => {
      auth.login(token.access_token)
      void navigate('/')
    },
  })

  const errorMessage = mutation.error instanceof ApiError ? mutation.error.message : null

  return (
    <Card maw={420} mx="auto" mt="xl" withBorder padding="lg">
      <form onSubmit={form.onSubmit((values) => mutation.mutate(values))}>
        <Stack>
          <Center>
            <Logo size={44} />
          </Center>
          <Title order={3}>{t('auth.login.title')}</Title>
          <TextInput
            label={t('auth.login.email')}
            type="email"
            required
            {...form.getInputProps('email')}
          />
          <PasswordInput
            label={t('auth.login.password')}
            required
            {...form.getInputProps('password')}
          />
          {errorMessage !== null && (
            <Text c="red" size="sm">
              {errorMessage}
            </Text>
          )}
          <Button type="submit" loading={mutation.isPending}>
            {t('auth.login.submit')}
          </Button>
          <Text size="sm" c="dimmed">
            {t('auth.login.noAccount')}{' '}
            <Anchor component={Link} to="/register" c="blue.5">
              {t('auth.login.registerLink')}
            </Anchor>
          </Text>
        </Stack>
      </form>
    </Card>
  )
}
