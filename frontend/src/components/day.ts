/** A day as a person writes it, such as 1 January 2027, in the reader's own time zone. */
export function day(time: string): string {
  return new Date(time).toLocaleDateString('en-IN', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })
}
