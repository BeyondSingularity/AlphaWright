import '@mantine/core/styles.css'
import '@mantine/notifications/styles.css'
import './index.css'
import './i18n'
import {
  ColorSchemeScript,
  createTheme,
  type MantineColorsTuple,
  MantineProvider,
} from '@mantine/core'
import { Notifications } from '@mantine/notifications'
import { QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { App } from './App'
import { AuthProvider } from './auth/AuthProvider'
import { queryClient } from './lib/queryClient'

const brand: MantineColorsTuple = [
  '#fff9e1',
  '#fff2cc',
  '#ffe79e',
  '#ffdc6b',
  '#ffd544',
  '#ffdd2d',
  '#f0c50f',
  '#d4ac00',
  '#b39000',
  '#8f7200',
]

const theme = createTheme({
  primaryColor: 'brand',
  primaryShade: { light: 5, dark: 6 },
  autoContrast: true,
  colors: { brand },
})

const rootElement = document.getElementById('root')
if (rootElement === null) throw new Error('Root element #root not found')

createRoot(rootElement).render(
  <StrictMode>
    <ColorSchemeScript defaultColorScheme="auto" />
    <MantineProvider theme={theme} defaultColorScheme="auto">
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          <Notifications />
          <App />
        </AuthProvider>
      </QueryClientProvider>
    </MantineProvider>
  </StrictMode>,
)
