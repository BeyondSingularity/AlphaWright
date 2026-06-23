import type { Template } from '../../api/catalog'

export type Mode = 'empty' | 'template' | 'draft' | 'bound'

export interface EditorSession {
  
  boundAlphaId: number | null
  template: Template | null
  promoted: boolean
  formula: string
  name: string
  description: string
}

export interface WorkingCopy {
  boundAlphaId: number | null
  formula: string
  name: string
  description: string
}

export interface SavedFields {
  formula: string
  name: string
  description: string
}

export const EMPTY_SESSION: EditorSession = {
  boundAlphaId: null,
  template: null,
  promoted: false,
  formula: '',
  name: '',
  description: '',
}

export function deriveMode(s: EditorSession): Mode {
  if (s.boundAlphaId !== null) return 'bound'
  if (s.template !== null && !s.promoted) return 'template'
  if (s.formula.trim() === '' && s.name === '' && s.description === '') return 'empty'
  return 'draft'
}

export function deriveDirty(s: EditorSession, saved: SavedFields | null): boolean {
  const mode = deriveMode(s)
  if (mode === 'empty' || mode === 'template') return false
  if (mode === 'draft') return true
  if (saved === null) return false
  return s.formula !== saved.formula || s.name !== saved.name || s.description !== saved.description
}

export function toWorkingCopy(s: EditorSession): WorkingCopy {
  return {
    boundAlphaId: s.boundAlphaId,
    formula: s.formula,
    name: s.name,
    description: s.description,
  }
}

const WORKING_COPY_KEY = 'editor_working_copy'

export function loadWorkingCopy(): WorkingCopy | null {
  const raw = localStorage.getItem(WORKING_COPY_KEY)
  if (raw === null) return null
  try {
    const parsed = JSON.parse(raw) as WorkingCopy
    if (typeof parsed.formula === 'string') return parsed
  } catch {
    
  }
  return null
}

export function saveWorkingCopy(wc: WorkingCopy): void {
  localStorage.setItem(WORKING_COPY_KEY, JSON.stringify(wc))
}

export function clearWorkingCopy(): void {
  localStorage.removeItem(WORKING_COPY_KEY)
}
