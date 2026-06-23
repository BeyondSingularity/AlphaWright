import { Badge, Group, Text } from '@mantine/core'
import { useTranslation } from 'react-i18next'

type Rung = 'backtest' | 'replay' | 'forward'

const COLOR: Record<Rung, string> = { backtest: 'gray', replay: 'blue', forward: 'teal' }

export function RungBadge({ rung }: { rung: Rung }) {
  const { t } = useTranslation()
  return (
    <Group gap="xs" align="center" wrap="nowrap">
      <Badge color={COLOR[rung]} variant="light">
        {t(`rung.${rung}.label`)}
      </Badge>
      <Text size="xs" c="dimmed">
        {t(`rung.${rung}.caveat`)}
      </Text>
    </Group>
  )
}
