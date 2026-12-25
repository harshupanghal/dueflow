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
