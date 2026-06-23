import {
  autocompletion,
  type Completion,
  type CompletionContext,
  type CompletionResult,
} from '@codemirror/autocomplete'
import { HighlightStyle, StreamLanguage, syntaxHighlighting } from '@codemirror/language'
import type { Extension } from '@codemirror/state'
import { hoverTooltip } from '@codemirror/view'
import { tags } from '@lezer/highlight'
import type { Vocabulary } from '../../api/dsl'
import type { Locale } from '../../i18n'

const dslHighlightStyle = HighlightStyle.define([
  { tag: tags.keyword, color: '#7048e8' }, 
  { tag: tags.variableName, color: '#0c8599' }, 
  { tag: tags.number, color: '#e8590c' },
  { tag: tags.operator, color: '#868e96' }, 
  { tag: tags.punctuation, color: '#868e96' },
  { tag: tags.typeName, color: '#2f9e44' }, 
])

export function dslTokenizer(vocab: Vocabulary): Extension {
  const operatorNames = new Set(vocab.operators.map((o) => o.name.toLowerCase()))
  const inputNames = new Set(vocab.inputs.map((i) => i.name.toLowerCase()))

  const language = StreamLanguage.define<unknown>({
    token(stream) {
      if (stream.eatSpace()) return null
      if (stream.match(/^(?:\d+\.?\d*|\.\d+)/)) return 'num'
      if (stream.match(/^[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?/)) {
        const word = stream.current().toLowerCase()
        if (word.startsWith('indclass')) return 'indclass'
        if (/^adv\d+$/.test(word)) return 'input'
        if (operatorNames.has(word)) return 'op'
        if (inputNames.has(word)) return 'input'
        return 'input' 
      }
     
      if (stream.match(/^(?:<=|>=|==|!=|&&|\|\||[-+*/^<>?:])/)) return 'sym'
      if (stream.match(/^[(),]/)) return 'punc'
      stream.next()
      return null
    },
    tokenTable: {
      op: tags.keyword,
      input: tags.variableName,
      indclass: tags.typeName,
      num: tags.number,
      sym: tags.operator,
      punc: tags.punctuation,
    },
  })

  return [language, syntaxHighlighting(dslHighlightStyle)]
}

interface DocInfo {
  title: string
  meaning: string
  example?: string
}

export function dslHover(vocab: Vocabulary, locale: Locale): Extension {
  const opByName = new Map(vocab.operators.map((o) => [o.name.toLowerCase(), o]))
  const inputByName = new Map(vocab.inputs.map((i) => [i.name.toLowerCase(), i]))
  const advForm = vocab.special_forms.find((f) => f.form.toLowerCase().startsWith('adv'))
  const indForm = vocab.special_forms.find((f) => f.form.toLowerCase().startsWith('indclass'))

  function lookup(word: string): DocInfo | null {
    const op = opByName.get(word)
    if (op !== undefined)
      return { title: op.signature, meaning: op.meaning[locale], example: op.example }
    const input = inputByName.get(word)
    if (input !== undefined) return { title: input.name, meaning: input.meaning[locale] }
    if (/^adv\d+$/.test(word) && advForm !== undefined) {
      return { title: advForm.form, meaning: advForm.meaning[locale], example: advForm.example }
    }
    if (word.startsWith('indclass') && indForm !== undefined) {
      return { title: indForm.form, meaning: indForm.meaning[locale], example: indForm.example }
    }
    return null
  }

  return hoverTooltip((view, pos) => {
    const line = view.state.doc.lineAt(pos)
    const rel = pos - line.from
    const re = /[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?/g
    let match: RegExpExecArray | null = re.exec(line.text)
    while (match !== null) {
      const start = match.index
      const end = start + match[0].length
      if (rel >= start && rel <= end) {
        const info = lookup(match[0].toLowerCase())
        if (info === null) return null
        const from = line.from + start
        const to = line.from + end
        return {
          pos: from,
          end: to,
          above: true,
          create() {
            const dom = document.createElement('div')
            dom.style.padding = '6px 8px'
            dom.style.maxWidth = '320px'
            const sig = document.createElement('div')
            sig.style.fontFamily = 'monospace'
            sig.style.fontWeight = '600'
            sig.textContent = info.title
            dom.appendChild(sig)
            const mean = document.createElement('div')
            mean.style.marginTop = '4px'
            mean.textContent = info.meaning
            dom.appendChild(mean)
            if (info.example !== undefined) {
              const ex = document.createElement('div')
              ex.style.fontFamily = 'monospace'
              ex.style.opacity = '0.7'
              ex.style.marginTop = '4px'
              ex.textContent = info.example
              dom.appendChild(ex)
            }
            return { dom }
          },
        }
      }
      match = re.exec(line.text)
    }
    return null
  })
}

function infoNode(meaning: string, signature?: string): () => HTMLElement {
  return () => {
    const dom = document.createElement('div')
    dom.style.maxWidth = '280px'
    const m = document.createElement('div')
    m.textContent = meaning
    dom.appendChild(m)
    if (signature !== undefined) {
      const s = document.createElement('div')
      s.style.fontFamily = 'monospace'
      s.style.opacity = '0.7'
      s.style.marginTop = '4px'
      s.textContent = signature
      dom.appendChild(s)
    }
    return dom
  }
}

export function dslCompletion(vocab: Vocabulary, locale: Locale): Extension {
  const advForm = vocab.special_forms.find((f) => f.form.toLowerCase().startsWith('adv'))
  const options: Completion[] = [
    ...vocab.operators.map((o) => ({
      label: o.name,
      type: 'function',
      info: infoNode(o.meaning[locale], o.signature),
    })),
    ...vocab.inputs.map((i) => ({ label: i.name, type: 'variable', info: i.meaning[locale] })),
    {
      label: 'adv',
      type: 'variable',
      info: advForm !== undefined ? advForm.meaning[locale] : undefined,
    },
    ...vocab.indclass_levels.map((lvl) => ({ label: `IndClass.${lvl}`, type: 'constant' })),
  ]

  function source(context: CompletionContext): CompletionResult | null {
    const word = context.matchBefore(/[A-Za-z_]\w*/)
    if (word === null || (word.from === word.to && !context.explicit)) return null
    return { from: word.from, options }
  }

  return autocompletion({ override: [source] })
}
