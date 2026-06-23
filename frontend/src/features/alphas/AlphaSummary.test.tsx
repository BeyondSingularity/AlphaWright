import { MantineProvider } from '@mantine/core'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import '../../i18n'
import type { Alpha } from '../../api/alphas'
import type { Meta } from '../../api/types'
import { EditorSessionContext, type EditorSessionValue } from '../workbench/EditorSessionContext'
import { AlphaSummary } from './AlphaSummary'

const alpha: Alpha = {
  id: 1,
  name: 'X',
  formula: 'close',
  description: null,
  ai_summary: {},
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
}

function renderSummary(llmEnabled: boolean) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const meta: Meta = { registration_open: true, plugins_tier: 'off', llm_enabled: llmEnabled }
  queryClient.setQueryData(['meta'], meta)
  const session = {
    state: { formula: 'close' },
    boundAlpha: alpha,
  } as unknown as EditorSessionValue
  return render(
    <QueryClientProvider client={queryClient}>
      <MantineProvider>
        <EditorSessionContext.Provider value={session}>
          <AlphaSummary />
        </EditorSessionContext.Provider>
      </MantineProvider>
    </QueryClientProvider>,
  )
}

describe('AlphaSummary keyless degradation', () => {
  it('renders no control when the server reports llm_enabled=false', () => {
    const { queryByRole } = renderSummary(false)
    expect(queryByRole('button')).toBeNull()
  })

  it('renders the generate control when llm_enabled=true', () => {
    const { queryByRole } = renderSummary(true)
    expect(queryByRole('button')).not.toBeNull()
  })
})
