import { Box, SegmentedControl } from '@mantine/core'
import { useTranslation } from 'react-i18next'
import { Outlet, useLocation, useNavigate } from 'react-router-dom'

type Tab = 'backtests' | 'replays' | 'forward'

export function TestsLayout() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const active: Tab = pathname.startsWith('/tests/replays')
    ? 'replays'
    : pathname.startsWith('/tests/forward')
      ? 'forward'
      : 'backtests'

  return (
    <Box>
      <SegmentedControl
        value={active}
        onChange={(value) => navigate(`/tests/${value}`)}
        data={[
          { value: 'backtests', label: t('tests.backtest') },
          { value: 'replays', label: t('tests.replay') },
          { value: 'forward', label: t('tests.forward') },
        ]}
        mb="md"
      />
      <Outlet />
    </Box>
  )
}
