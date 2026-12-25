# One person, several workspaces

Asked for by the user on 2026-12-25: "using 1 email I join two workspaces, in one as owner, in one as accountant, and during Google sign-in what about the workspace name". This replaces the approved assumption FR1.6 ("a user belongs to exactly one workspace in the MVP").

## What was wrong

- An address could belong to one workspace only. Inviting someone who already had an account was refused with "That address already has an account", which also told the inviter that the address uses DueFlow.
- The invitation page asked everyone to choose a password, and could not be finished with Google.
- "Continue with Google" on the sign-in page failed for a new person ("create a workspace"), and on the sign-up page it failed unless a workspace name had been typed first.
- An invited person who pressed Google before opening the invitation was told to create a workspace of their own.
- Signing up with an address already in use said "check your email", and nothing ever arrived.
- If somebody signed up with an address that was not theirs, and its real owner later came in through Google, the stranger's password kept working.

## Decision

- **A row in `app_user` is a membership**: one person in one workspace with one role. The same address may have one row in each workspace (`unique (workspace_id, email)` in place of `unique (email)`; migration `0021`). Every record, approval and audit entry keeps pointing at the membership, so tenant isolation works as before.
- **The address is the account.** All memberships of one address share one password and one verified state. Only `identity/accounts.py` reads or changes memberships by address, under a lock on the address.
- **A session is still for one workspace and one role.** Changing workspace ends the session and opens another, with a new cookie and CSRF token, and is written to the audit log of the workspace entered. No request ever acts in two workspaces.
- An invitation adds a membership. Someone with an account does not choose a password again.

Alternative rejected: a separate `account` table. It stores the password once, but moves live credentials between tables and breaks the running version during a deploy. The chosen change only swaps one constraint and adds one column. The cost is that a password change writes every membership of the address.

## What people see

| Situation | What happens |
|---|---|
| Sign in, one workspace, no invitation | Straight to Cases |
| Sign in, several workspaces or an invitation waiting | "Choose a workspace": each with its name and the person's role, last used first; invitations with Join |
| Already in | The sidebar shows the workspace name and role; the menu there switches, or creates another workspace |
| Google, address known | Signed in |
| Google, address new | The next screen asks for the workspace name. If invitations wait for that address, they are offered first |
| Invitation, no account | Choose a password, or continue with Google using the invited address |
| Invitation, has an account | One button, "Join"; then sign in, or straight in if already signed in as that address |
| Sign up with an address in use | The same answer on screen as always; the email says there is an account already and how to add a workspace |

## Interface (all additive)

- `Me` gains `workspaceName`, `workspaces` and `invitations`.
- `POST /v1/auth/google` may carry `inviteId`. With no account and neither `workspaceName` nor `inviteId` it answers 422 with `reason: "no_account"`, the address and its open invitations.
- `POST /v1/invites/preview` `{token}`: address, workspace, role, whether an account exists. The token was mailed to that address, so its holder may know this.
- `POST /v1/invites/accept`: `password` is needed only when there is no account.
- `POST /v1/workspaces` `{name}`, `POST /v1/workspaces/switch` `{workspaceId}`, `POST /v1/workspaces/join` `{inviteId}`: signed in, CSRF checked, each answers with the new `Me`.

## Security rules, each with a test

- Switching to a workspace one is not an active member of is "not found".
- Removal from one workspace ends only that membership.
- A password reset ends the sessions of every membership.
- An invitation can be taken only by its own address.
- Google proving an address that was never verified replaces the password that was set before.
