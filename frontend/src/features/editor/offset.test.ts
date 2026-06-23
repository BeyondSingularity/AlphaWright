import { describe, expect, it } from 'vitest'
import { positionToOffset, wordEndFrom } from './offset'

describe('positionToOffset', () => {
  it('maps a column on the single line of a formula (1-based → 0-based)', () => {
    expect(positionToOffset('rank(close)', 1, 1)).toBe(0)
    expect(positionToOffset('rank(close)', 1, 6)).toBe(5)
  })

  it('accounts for earlier lines', () => {
    expect(positionToOffset('a +\nb', 2, 1)).toBe(4) 
  })

  it('clamps past-the-end positions (e.g. unexpected EOF)', () => {
    expect(positionToOffset('close', 1, 99)).toBe(5)
  })

  it('never returns a negative offset', () => {
    expect(positionToOffset('close', 1, 0)).toBe(0)
  })
})

describe('wordEndFrom', () => {
  it('extends over a whole identifier', () => {
    expect(wordEndFrom('rank(foobar)', 5)).toBe(11)
  })

  it('includes the dotted IndClass tail', () => {
    expect(wordEndFrom('IndClass.sector', 0)).toBe(15)
  })

  it('falls back to one char on a non-word start', () => {
    expect(wordEndFrom('a + b', 2)).toBe(3)
  })
})
