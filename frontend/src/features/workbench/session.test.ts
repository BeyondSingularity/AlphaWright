import { describe, expect, it } from 'vitest'
import type { Template } from '../../api/catalog'
import { deriveDirty, deriveMode, type EditorSession, EMPTY_SESSION } from './session'

const template: Template = {
  slug: 't',
  category: 'momentum',
  formula: 'close',
  name: { ru: 'имя', en: 'name' },
  description: { ru: 'описание', en: 'description' },
}

function session(over: Partial<EditorSession>): EditorSession {
  return { ...EMPTY_SESSION, ...over }
}

describe('deriveMode', () => {
  it('is empty when nothing is open and the editor is blank', () => {
    expect(deriveMode(EMPTY_SESSION)).toBe('empty')
  })

  it('is template for a pristine open template', () => {
    expect(deriveMode(session({ template, formula: template.formula }))).toBe('template')
  })

  it('promotes to draft once the template is edited', () => {
    expect(deriveMode(session({ template, formula: 'open', promoted: true }))).toBe('draft')
  })

  it('is draft for from-scratch content', () => {
    expect(deriveMode(session({ formula: 'close' }))).toBe('draft')
  })

  it('is bound when an alpha id is set', () => {
    expect(deriveMode(session({ boundAlphaId: 5, formula: 'close' }))).toBe('bound')
  })
})

describe('deriveDirty', () => {
  it('treats empty and a pristine template as clean', () => {
    expect(deriveDirty(EMPTY_SESSION, null)).toBe(false)
    expect(deriveDirty(session({ template, formula: template.formula }), null)).toBe(false)
  })

  it('treats any draft as dirty', () => {
    expect(deriveDirty(session({ formula: 'close' }), null)).toBe(true)
    expect(deriveDirty(session({ template, formula: 'edited', promoted: true }), null)).toBe(true)
  })

  it('treats a bound alpha as dirty only when it differs from its saved row', () => {
    const s = session({ boundAlphaId: 1, formula: 'close', name: 'A', description: 'd' })
    expect(deriveDirty(s, { formula: 'close', name: 'A', description: 'd' })).toBe(false)
    expect(deriveDirty(s, { formula: 'open', name: 'A', description: 'd' })).toBe(true)
    expect(deriveDirty(s, { formula: 'close', name: 'B', description: 'd' })).toBe(true)
  })
})
