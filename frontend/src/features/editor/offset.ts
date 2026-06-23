export function positionToOffset(text: string, line: number, column: number): number {
  const lines = text.split('\n')
  let offset = 0
  for (let i = 0; i < line - 1 && i < lines.length; i++) {
    offset += lines[i].length + 1 // +1 for the newline that split() removed
  }
  offset += column - 1
  return Math.max(0, Math.min(offset, text.length))
}

export function wordEndFrom(text: string, from: number): number {
  let to = from
  while (to < text.length && /[A-Za-z0-9_.]/.test(text[to])) to++
  return to > from ? to : Math.min(from + 1, text.length)
}
