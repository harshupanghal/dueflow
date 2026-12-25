/** An amount from the backend with its digits grouped the Indian way (1020700.00 → 10,20,700.00).
 *  Only the look changes: the text is never read as a number. Anything else is returned as it is. */
export function money(amount: string): string {
  const parts = /^(-?)(\d+)(\.\d+)?$/.exec(amount)
  if (!parts) return amount
  const [, sign, whole, rest = ''] = parts
  const head = whole.slice(0, -3).replace(/\B(?=(\d{2})+$)/g, ',')
  return `${sign}${head && `${head},`}${whole.slice(-3)}${rest}`
}
