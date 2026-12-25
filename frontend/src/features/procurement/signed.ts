/** A difference from the backend with its sign shown; zero has none and unknown is a dash. */
export function signed(difference: string | null): string {
  if (difference === null) return '—'
  return difference.startsWith('-') || Number(difference) === 0 ? difference : `+${difference}`
}
