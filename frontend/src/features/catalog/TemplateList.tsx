import { Accordion, Stack, Text, UnstyledButton } from '@mantine/core'
import { useTranslation } from 'react-i18next'
import { type Template, useCatalog } from '../../api/catalog'
import { useLocale } from '../../i18n/useLocale'
import { groupByCategory } from './grouping'

export function TemplateList({ onOpen }: { onOpen: (template: Template) => void }) {
  const { t } = useTranslation()
  const locale = useLocale()
  const { data, isPending, isError } = useCatalog()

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
        {t('catalog.error')}
      </Text>
    )
  }

  const groups = groupByCategory(data)
  return (
    <Accordion multiple defaultValue={groups.map(([category]) => category)} variant="contained">
      {groups.map(([category, templates]) => (
        <Accordion.Item key={category} value={category}>
          <Accordion.Control>
            {t(`catalog.category.${category}`, { defaultValue: category })}
          </Accordion.Control>
          <Accordion.Panel>
            <Stack gap="xs">
              {templates.map((template) => (
                <UnstyledButton
                  key={template.slug}
                  onClick={() => onOpen(template)}
                  style={{ width: '100%' }}
                >
                  <Text size="sm">{template.name[locale]}</Text>
                </UnstyledButton>
              ))}
            </Stack>
          </Accordion.Panel>
        </Accordion.Item>
      ))}
    </Accordion>
  )
}
