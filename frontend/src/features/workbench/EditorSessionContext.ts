import { createContext, useContext } from 'react'
import type { useEditorSession } from './useEditorSession'

export type EditorSessionValue = ReturnType<typeof useEditorSession>

export const EditorSessionContext = createContext<EditorSessionValue | null>(null)

export function useSession(): EditorSessionValue {
  const ctx = useContext(EditorSessionContext)
  if (ctx === null) throw new Error('useSession must be used within the workbench')
  return ctx
}
