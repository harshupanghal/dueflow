// Whether the person may do something is decided by the backend (`platform/authz.py`) and sent as
// `allowedActions`. The UI only looks the name up there; it never infers permission itself.

/** True only when `allowedActions` contains exactly `action` (case-sensitive). */
export function useCan(
  allowedActions: readonly string[] | null | undefined,
  action: string,
): boolean {
  return Array.isArray(allowedActions) && allowedActions.includes(action)
}
