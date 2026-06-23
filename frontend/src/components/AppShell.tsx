import {
  ActionIcon,
  Anchor,
  Button,
  Group,
  AppShell as MantineAppShell,
  useComputedColorScheme,
  useMantineColorScheme,
} from '@mantine/core'
import { IconMoon, IconSun } from '@tabler/icons-react'
import { useTranslation } from 'react-i18next'
import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/context'
import { LanguageSwitch } from './LanguageSwitch'
import { Logo } from './Logo'

function NavButton({ to, label, active }: { to: string; label: string; active: boolean }) {
  return (
    <Button
      component={Link}
      to={to}
      variant="subtle"
      color="gray"
      size="compact-sm"
      bg={active ? 'var(--mantine-primary-color-light)' : undefined}
    >
      {label}
    </Button>
  )
}

export function AppShell() {
  const { t } = useTranslation()
  const { isAuthenticated, logout } = useAuth()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const { setColorScheme } = useMantineColorScheme()
  const computedScheme = useComputedColorScheme('light')

  const handleLogout = () => {
    logout()
    void navigate('/login')
  }

  const toggleScheme = () => setColorScheme(computedScheme === 'dark' ? 'light' : 'dark')

 
  const editorActive =
    pathname === '/' || pathname.startsWith('/editor') || pathname.startsWith('/alphas')
  const testsActive = pathname.startsWith('/tests')
  const accountActive = pathname.startsWith('/account')

  return (
    <MantineAppShell header={{ height: 56 }} padding="md">
      <MantineAppShell.Header>
        <Group h="100%" px="md" wrap="nowrap" gap="md">
          <Group flex={1} justify="flex-start" wrap="nowrap">
            <Anchor component={Link} to="/" underline="never" aria-label={t('app.title')}>
              <Logo />
            </Anchor>
          </Group>

          {isAuthenticated && (
            <Group wrap="nowrap" gap="xs" justify="center">
              <NavButton to="/editor" label={t('nav.editor')} active={editorActive} />
              <NavButton to="/tests/backtests" label={t('nav.tests')} active={testsActive} />
              <NavButton to="/account" label={t('nav.account')} active={accountActive} />
            </Group>
          )}

          <Group flex={1} justify="flex-end" gap="sm" wrap="nowrap">
            <ActionIcon
              variant="default"
              size="lg"
              onClick={toggleScheme}
              aria-label={t('common.toggleTheme')}
            >
              {computedScheme === 'dark' ? <IconSun size={18} /> : <IconMoon size={18} />}
            </ActionIcon>
            <LanguageSwitch />
            {isAuthenticated ? (
              <Button variant="light" size="compact-sm" onClick={handleLogout}>
                {t('nav.logout')}
              </Button>
            ) : (
              <Button component={Link} to="/login" size="compact-sm">
                {t('nav.login')}
              </Button>
            )}
          </Group>
        </Group>
      </MantineAppShell.Header>
      <MantineAppShell.Main>
        <Outlet />
      </MantineAppShell.Main>
    </MantineAppShell>
  )
}
