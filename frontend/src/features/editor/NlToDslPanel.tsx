import { Button, Card, Group, Stack, Text, Textarea, Title } from '@mantine/core'
import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { ApiError } from '../../api/errors'
import { translateFormula } from '../../api/llm'

export function NlToDslPanel({
  onTranslated,
}: {
  onTranslated: (dsl: string, prompt: string) => void
}) {
  const { t } = useTranslation()
  const [prompt, setPrompt] = useState('')
  const mutation = useMutation({
    mutationFn: translateFormula,
    onSuccess: (result) => onTranslated(result.dsl, prompt),
  })
  const errorMessage = mutation.error instanceof ApiError ? mutation.error.message : null

  return (
    <Card withBorder padding="lg">
      <Stack>
        <div>
          <Title order={5}>{t('editor.nl.title')}</Title>
          <Text size="xs" c="dimmed">
            {t('editor.nl.hint')}
          </Text>
        </div>
        <Textarea
          value={prompt}
          onChange={(event) => setPrompt(event.currentTarget.value)}
          placeholder={t('editor.nl.placeholder')}
          autosize
          minRows={2}
        />
        {errorMessage !== null && (
          <Text c="red" size="sm">
            {errorMessage}
          </Text>
        )}
        <Group>
          <Button
            onClick={() => mutation.mutate(prompt)}
            loading={mutation.isPending}
            disabled={prompt.trim() === ''}
          >
            {t('editor.nl.translate')}
          </Button>
        </Group>
      </Stack>
    </Card>
  )
}
