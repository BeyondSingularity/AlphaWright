import { Box, Flex } from '@mantine/core'
import { useParams } from 'react-router-dom'
import { ForwardDetail } from './ForwardDetail'
import { ForwardList } from './ForwardList'
import { ForwardStart } from './ForwardStart'

export function ForwardArea() {
  const { id } = useParams()
  const testId = id != null && /^\d+$/.test(id) ? Number(id) : null

  return (
    <Flex gap="md" align="flex-start">
      <ForwardList />
      <Box flex={1} miw={0}>
        {testId !== null ? <ForwardDetail id={testId} /> : <ForwardStart />}
      </Box>
    </Flex>
  )
}
