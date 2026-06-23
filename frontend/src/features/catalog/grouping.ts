import type { Template } from '../../api/catalog'

export function groupByCategory(templates: Template[]): [string, Template[]][] {
  const groups = new Map<string, Template[]>()
  for (const template of templates) {
    const existing = groups.get(template.category)
    if (existing === undefined) groups.set(template.category, [template])
    else existing.push(template)
  }
  return [...groups.entries()]
}
