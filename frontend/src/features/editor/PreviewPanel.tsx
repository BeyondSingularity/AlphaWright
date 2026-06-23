import { Button, Card, Group, Stack, Text, Title } from '@mantine/core'
import { useMutation } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { previewFormula } from '../../api/dsl'
import { ApiError } from '../../api/errors'
import { groupBySector } from './format'
import { MatrixTable } from './MatrixTable'

export function PreviewPanel({ formula }: { formula: string }) {
  const { t } = useTranslation()
  const mutation = useMutation({ mutationFn: previewFormula })
  const errorMessage = mutation.error instanceof ApiError ? mutation.error.message : null
  const result = mutation.data

  return (
    <Card withBorder padding="lg">
      <Stack>
        <Group justify="space-between" align="flex-start" wrap="nowrap">
          <div style={{ minWidth: 0 }}>
            <Title order={5}>{t('editor.preview.title')}</Title>
            <Text size="xs" c="dimmed">
              {t('editor.preview.hint')}
            </Text>
          </div>
          <Button
            onClick={() => mutation.mutate(formula)}
            loading={mutation.isPending}
            disabled={formula.trim() === ''}
            style={{ flexShrink: 0 }}
          >
            {t('editor.preview.run')}
          </Button>
        </Group>
        {errorMessage !== null && (
          <Text c="red" size="sm">
            {errorMessage}
          </Text>
        )}
        {result !== undefined && (
          <Stack gap="sm">
            {result.sectors !== null && (
              <Group gap="md" wrap="wrap">
                <Text size="xs" c="dimmed" fw={600}>
                  {t('editor.preview.sectors')}
                </Text>
                {groupBySector(result.tickers, result.sectors).map(([sector, names]) => (
                  <Text key={sector} size="xs">
                    <Text span fw={600}>
                      {sector}
                    </Text>
                    : {names.join(', ')}
                  </Text>
                ))}
              </Group>
            )}
            <Text fw={600} size="sm">
              {t('editor.preview.signal')}
            </Text>
            <MatrixTable
              timestamps={result.timestamps}
              tickers={result.tickers}
              data={result.signal}
            />
            {Object.entries(result.inputs).map(([name, data]) => (
              <Stack key={name} gap={4}>
                <Text fw={600} size="sm" ff="monospace">
                  {name}
                </Text>
                <MatrixTable timestamps={result.timestamps} tickers={result.tickers} data={data} />
              </Stack>
            ))}
          </Stack>
        )}
      </Stack>
    </Card>
  )
}
