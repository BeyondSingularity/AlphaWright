import { Box, Flex } from '@mantine/core'
import { useParams } from 'react-router-dom'
import { ReplayConfig } from './ReplayConfig'
import { ReplayHistory } from './ReplayHistory'
import { ReplayResult } from './ReplayResult'

export function ReplayArea() {
  const { id } = useParams()
  const replayId = id != null && /^\d+$/.test(id) ? Number(id) : null

  return (
    <Flex gap="md" align="flex-start">
      <ReplayHistory />
      <Box flex={1} miw={0}>
        {replayId !== null ? <ReplayResult id={replayId} /> : <ReplayConfig />}
      </Box>
    </Flex>
  )
}
