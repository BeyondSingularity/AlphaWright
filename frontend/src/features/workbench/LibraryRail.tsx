import { Paper, SegmentedControl, Stack } from '@mantine/core'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { AlphaList } from '../alphas/AlphaList'
import { TemplateList } from '../catalog/TemplateList'
import { useSession } from './EditorSessionContext'

type Segment = 'templates' | 'alphas'
const SEGMENT_KEY = 'library_segment'

export function LibraryRail() {
  const { t } = useTranslation()
  const { openTemplate } = useSession()
  const [segment, setSegment] = useState<Segment>(() =>
    localStorage.getItem(SEGMENT_KEY) === 'alphas' ? 'alphas' : 'templates',
  )

  useEffect(() => {
    localStorage.setItem(SEGMENT_KEY, segment)
  }, [segment])

  return (
    <Paper withBorder p="md" flex="0 0 260px">
      <Stack gap="sm">
        <SegmentedControl
          fullWidth
          value={segment}
          onChange={(value) => setSegment(value as Segment)}
          data={[
            { value: 'templates', label: t('workbench.library.templates') },
            { value: 'alphas', label: t('workbench.library.myAlphas') },
          ]}
        />
        {segment === 'templates' ? <TemplateList onOpen={openTemplate} /> : <AlphaList />}
      </Stack>
    </Paper>
  )
}
