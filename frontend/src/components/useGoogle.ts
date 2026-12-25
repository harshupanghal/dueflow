import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ApiError } from '../api/client'
import { firstPage } from '../api/firstPage'
import { useSession } from '../api/session'
import type { Invitation } from '../api/types'
import { useAction } from '../api/useAction'

/** A Google address DueFlow does not know yet: what it can do next. */
export interface NewAddress {
  idToken: string
  email: string
  invitations: Invitation[]
}

/** Signing in with Google. An address with no account is not a failure: `newAddress` then says who
 *  it is, and the same identity token is sent again with a workspace name or an invitation. */
export function useGoogle(landing: typeof firstPage = firstPage) {
  const { signInWithGoogle } = useSession()
  const navigate = useNavigate()
  const { busy, error, run, clear } = useAction()
  const [newAddress, setNewAddress] = useState<NewAddress | null>(null)

  async function send(idToken: string, more: { workspaceName?: string; inviteId?: string } = {}) {
    const me = await run(async () => {
      try {
        return await signInWithGoogle({ idToken, ...more })
      } catch (e) {
        if (!(e instanceof ApiError) || e.details.reason !== 'no_account') throw e
        const { email, invitations } = e.details as Omit<NewAddress, 'idToken'>
        setNewAddress({ idToken, email, invitations })
        return null
      }
    })
    if (me) navigate(more.workspaceName || more.inviteId ? '/cases' : landing(me))
  }

  function startOver() {
    clear()
    setNewAddress(null)
  }

  return { busy, error, newAddress, send, startOver }
}
