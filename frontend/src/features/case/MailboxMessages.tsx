import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import type { components } from '../../api/schema'
import { useAction } from '../../api/useAction'
import { useConnections } from '../../api/useConnections'
import { ErrorLine } from '../../components/Field'

type Messages = components['schemas']['MailboxMessages']
type Message = Messages['messages'][number]

interface Props {
  caseId: string
  busy: boolean
  /** The chosen message, as if a person had saved it from their mail program. */
  onOpened: (file: File) => void
}

function sentOn(message: Message) {
  const sent = new Date(message.sent)
  return Number.isNaN(sent.getTime()) ? message.sent : sent.toLocaleString()
}

function nothing({ hasContacts }: Messages) {
  return hasContacts
    ? 'No message from the contacts of this buyer in the last 180 days.'
    : 'This buyer has no saved contact yet. Add one, and messages from that address appear here.'
}

/** Messages from this buyer's contacts in the connected mailbox; asked for only when wanted. */
export function MailboxMessages({ caseId, busy, onOpened }: Props) {
  const { has } = useConnections()
  const { busy: asking, error, run } = useAction()
  const [found, setFound] = useState<Messages | null>(null)
  const path = `/v1/cases/${caseId}/mailbox`
  if (!has('mailbox')) return null

  async function look() {
    setFound((await run(() => api.get<Messages>(path))) ?? null)
  }

  async function open(message: Message) {
    const whole = await run(() => api.file(`${path}/${message.messageId}`))
    if (whole) onOpened(new File([whole], `${message.messageId}.eml`))
  }

  return (
    <Box sx={{ my: 4 }}>
      <Button
        variant="outlined"
        data-testid="mailbox-look"
        disabled={asking || busy}
        onClick={() => void look()}
      >
        {asking ? 'Asking the mailbox…' : 'Look in the mailbox'}
      </Button>
      <ErrorLine message={error} />
      {found?.messages.length === 0 && (
        <Typography variant="body2" role="status" sx={{ mt: 3 }}>
          {nothing(found)}
        </Typography>
      )}
      <Box component="ul" sx={{ listStyle: 'none', m: 0, mt: 3, p: 0 }}>
        {found?.messages.map((m) => (
          <Box
            component="li"
            key={m.messageId}
            data-testid="mailbox-message"
            sx={{ py: 2, borderTop: 1, borderColor: 'divider' }}
          >
            <Button
              sx={{ textAlign: 'left', ml: -2, overflowWrap: 'anywhere' }}
              disabled={asking || busy || m.tooLarge}
              onClick={() => void open(m)}
            >
              {m.subject || 'No subject'}
            </Button>
            <Typography variant="body2" color="textSecondary">
              {m.senderAddress}, {sentOn(m)}
              {m.tooLarge && '. Larger than 10 MB, so save its files and add them.'}
            </Typography>
          </Box>
        ))}
      </Box>
    </Box>
  )
}
