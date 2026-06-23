import { Box, Flex } from '@mantine/core'
import { useParams } from 'react-router-dom'
import { BacktestConfig } from './BacktestConfig'
import { BacktestHistory } from './BacktestHistory'
import { BacktestResult } from './BacktestResult'

export interface BacktestRunState {
  alphaId?: number | null
}

export function BacktestArea() {
  const { id } = useParams()
  const backtestId = id != null && /^\d+$/.test(id) ? Number(id) : null

  return (
    <Flex gap="md" align="flex-start">
      <BacktestHistory />
      <Box flex={1} miw={0}>
        {backtestId !== null ? <BacktestResult id={backtestId} /> : <BacktestConfig />}
      </Box>
    </Flex>
  )
}
