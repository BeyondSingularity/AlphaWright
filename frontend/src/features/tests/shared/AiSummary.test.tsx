import { MantineProvider } from '@mantine/core'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import '../../../i18n'
import type { Meta } from '../../../api/types'
import { AiSummary } from './AiSummary'

function renderSummary(llmEnabled: boolean) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const meta: Meta = { registration_open: true, plugins_tier: 'off', llm_enabled: llmEnabled }
  queryClient.setQueryData(['meta'], meta)
  return render(
    <QueryClientProvider client={queryClient}>
      <MantineProvider>
        <AiSummary aiSummary={{}} isPending={false} onGenerate={() => {}} />
      </MantineProvider>
    </QueryClientProvider>,
  )
}

describe('AiSummary keyless degradation', () => {
  it('renders no control when llm_enabled=false', () => {
    expect(renderSummary(false).queryByRole('button')).toBeNull()
  })

  it('renders the generate control when llm_enabled=true', () => {
    expect(renderSummary(true).queryByRole('button')).not.toBeNull()
  })
})
