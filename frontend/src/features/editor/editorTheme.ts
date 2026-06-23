import type { Extension } from '@codemirror/state'
import { EditorView } from '@codemirror/view'

export function editorChromeTheme(dark: boolean): Extension {
  return EditorView.theme(
    {
      '&': { backgroundColor: 'transparent', fontSize: '14px', width: '100%' },
      '.cm-content': {
        fontFamily: 'var(--mantine-font-family-monospace, monospace)',
        color: 'var(--mantine-color-text)',
        caretColor: 'var(--mantine-color-text)',
        padding: '8px 4px',
      },
      '&.cm-focused': { outline: 'none' },
      '.cm-cursor, .cm-dropCursor': { borderLeftColor: 'var(--mantine-color-text)' },
      '.cm-tooltip': {
        backgroundColor: 'var(--mantine-color-body)',
        color: 'var(--mantine-color-text)',
        border: '1px solid var(--mantine-color-default-border)',
        borderRadius: '4px',
      },
      '.cm-tooltip.cm-tooltip-autocomplete > ul > li[aria-selected]': {
        backgroundColor: 'var(--mantine-color-default-hover)',
        color: 'var(--mantine-color-text)',
      },
    },
    { dark },
  )
}
