export interface Member {
  userId: string
  email: string
  role: string
}

export interface Invite {
  inviteId: string
  email: string
  role: string
  status: 'pending' | 'expired'
}

export interface Team {
  users: Member[]
  invites: Invite[]
}

export const ROLE_NAMES: Record<string, string> = {
  owner: 'Owner',
  'accounts-executive': 'Accounts executive',
}
