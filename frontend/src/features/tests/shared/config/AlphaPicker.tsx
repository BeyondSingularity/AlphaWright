import { Code, Select } from '@mantine/core'
import { useTranslation } from 'react-i18next'
import { useAlphas } from '../../../../api/alphas'

export function AlphaPicker({
  alphaId,
  onChange,
}: {
  alphaId: number | null
  onChange: (id: number | null) => void
}) {
  const { t } = useTranslation()
  const { data: alphas } = useAlphas()
  const selected = alphas?.find((a) => a.id === alphaId) ?? null

  return (
    <>
      <Select
        label={t('config.alpha')}
        data={(alphas ?? []).map((a) => ({ value: String(a.id), label: a.name }))}
        value={alphaId !== null ? String(alphaId) : null}
        onChange={(v) => onChange(v !== null ? Number(v) : null)}
      />
      {selected !== null && <Code block>{selected.formula}</Code>}
    </>
  )
}
