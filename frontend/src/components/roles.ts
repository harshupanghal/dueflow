export const ROLE_NAMES: Record<string, string> = {
  owner: 'Owner',
  'accounts-executive': 'Accounts executive',
}

/** How a role is written on screen. */
export const roleName = (role: string) => ROLE_NAMES[role] ?? role
