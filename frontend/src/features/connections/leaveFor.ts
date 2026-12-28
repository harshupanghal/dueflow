/** Opens another site's sign-in page in place of this one. */
export function leaveFor(url: string): void {
  window.location.assign(url)
}
