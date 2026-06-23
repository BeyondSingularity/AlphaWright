import { describe, expect, it } from 'vitest'
import type { Template } from '../../api/catalog'
import { groupByCategory } from './grouping'

function tmpl(slug: string, category: string): Template {
  return {
    slug,
    category,
    formula: 'close',
    name: { ru: '', en: '' },
    description: { ru: '', en: '' },
  }
}

describe('groupByCategory', () => {
  it('groups templates by category, keeping first-seen category order', () => {
    const result = groupByCategory([tmpl('a', 'x'), tmpl('b', 'y'), tmpl('c', 'x')])
    expect(result.map(([category]) => category)).toEqual(['x', 'y'])
    expect(result[0][1].map((t) => t.slug)).toEqual(['a', 'c'])
    expect(result[1][1].map((t) => t.slug)).toEqual(['b'])
  })

  it('returns an empty list for no templates', () => {
    expect(groupByCategory([])).toEqual([])
  })
})
