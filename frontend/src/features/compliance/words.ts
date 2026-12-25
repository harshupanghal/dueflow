import type { RecordCopy } from './types'

/** The dates a person typed from the copy. */
export function validity(copy: RecordCopy): string {
  const from = copy.validFrom ? `from ${copy.validFrom} ` : ''
  if (copy.noExpiry) return `valid ${from}without an end`
  return copy.expiresOn ? `valid ${from}until ${copy.expiresOn}` : `${from}end date not recorded`
}
