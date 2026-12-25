import type { RecordCopy } from './types'

/** The dates a person typed from the copy. */
export function validity(copy: RecordCopy): string {
  const from = copy.validFrom ? `from ${copy.validFrom} ` : ''
  if (copy.noExpiry) return `valid ${from}without an end`
  return copy.expiresOn ? `valid ${from}until ${copy.expiresOn}` : `${from}end date not recorded`
}

/** "No invoice in the case" and "No delivery proof in the case" as one list: Invoice, delivery
 *  proof. A sentence that reads differently is kept as it is. */
export function missingDocuments(texts: string[]): string[] {
  return texts.map((text, i) => {
    const name = /^No (.+) in the case$/.exec(text)?.[1] ?? text
    return i === 0 ? name.charAt(0).toUpperCase() + name.slice(1) : name
  })
}
