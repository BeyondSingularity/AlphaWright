import { type Diagnostic, linter } from '@codemirror/lint'
import { EditorView } from '@codemirror/view'
import { useComputedColorScheme } from '@mantine/core'
import CodeMirror from '@uiw/react-codemirror'
import { useMemo, useRef } from 'react'
import { useVocabulary } from '../../api/dsl'
import { type ValidationState, validateFormula, validationFromError } from '../../api/validate'
import { useLocale } from '../../i18n/useLocale'
import { dslCompletion, dslHover, dslTokenizer } from './dslLanguage'
import { editorChromeTheme } from './editorTheme'
import { positionToOffset, wordEndFrom } from './offset'

interface FormulaEditorProps {
  value: string
  onChange: (value: string) => void
  onValidation?: (state: ValidationState) => void
  minHeight?: string
}

export function FormulaEditor({
  value,
  onChange,
  onValidation,
  minHeight = '90px',
}: FormulaEditorProps) {
  const locale = useLocale()
  const colorScheme = useComputedColorScheme('light')
  const { data: vocab } = useVocabulary()
  const onValidationRef = useRef(onValidation)
  onValidationRef.current = onValidation

  const dslLinter = useMemo(
    () =>
      linter(
        async (view): Promise<Diagnostic[]> => {
          const text = view.state.doc.toString()
          if (text.trim() === '') {
            onValidationRef.current?.({ status: 'empty' })
            return []
          }
          try {
            const result = await validateFormula(text)
            onValidationRef.current?.({ status: 'valid', type: result.type })
            return []
          } catch (error) {
            const state = validationFromError(error)
            onValidationRef.current?.(state)
            if (state.status !== 'invalid') return []
            if (state.line !== null && state.column !== null) {
              const from = positionToOffset(text, state.line, state.column)
              return [
                { from, to: wordEndFrom(text, from), severity: 'error', message: state.message },
              ]
            }
            return [{ from: 0, to: text.length, severity: 'error', message: state.message }]
          }
        },
        { delay: 400 },
      ),
    [],
  )

  const extensions = useMemo(() => {
    const exts = [EditorView.lineWrapping, editorChromeTheme(colorScheme === 'dark'), dslLinter]
    if (vocab !== undefined) {
      exts.unshift(dslTokenizer(vocab), dslHover(vocab, locale), dslCompletion(vocab, locale))
    }
    return exts
  }, [vocab, locale, colorScheme, dslLinter])

  return (
    <CodeMirror
      value={value}
      onChange={onChange}
      extensions={extensions}
      theme="none"
      width="100%"
      minHeight={minHeight}
      basicSetup={{
        lineNumbers: false,
        foldGutter: false,
        autocompletion: false,
        highlightActiveLine: false,
      }}
    />
  )
}
