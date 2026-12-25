import type { Me } from './types'

export const CHOOSE = '/workspaces'

/** Where someone lands after signing in: a choice only when there is one to make. */
export function firstPage(me: Me): string {
  const choices = (me.workspaces?.length ?? 1) + (me.invitations?.length ?? 0)
  return choices > 1 ? CHOOSE : '/cases'
}
