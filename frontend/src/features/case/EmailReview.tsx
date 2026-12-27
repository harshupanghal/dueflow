import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { Field } from '../../components/Field'
import { QuietSelect } from '../../components/QuietSelect'
import type { EmailView } from './EmailFileImport'
import { fileSize, refusalText } from './labels'

const TYPES = [
  { value: 'po', label: 'Purchase order' },
  { value: 'invoice', label: 'Invoice' },
  { value: 'delivery-evidence', label: 'Delivery challan' },
  { value: 'buyer-receipt', label: 'Goods receipt' },
  { value: 'other', label: 'Other document' },
]

interface Props {
  email: EmailView
  textLabel: string
  /** Characters the case takes; 0 when it takes no text. */
  longest: number
  busy: boolean
  onAdd: (text: string, types: Record<number, string>) => void
}

/** Who and when stand on top of the text, so the case keeps where the words came from. */
function written({ senderName, senderAddress, sentAt, subject, text }: EmailView): string {
  const who = senderName ? `${senderName} <${senderAddress}>` : senderAddress
  const head = [`From: ${who}`, sentAt && `Date: ${sentAt}`, subject && `Subject: ${subject}`]
  return `${head.filter(Boolean).join('\n')}\n\n${text}`
}

/** What a saved email holds, before anything of it is added to the case. */
export function EmailReview({ email, textLabel, longest, busy, onAdd }: Props) {
  const [text, setText] = useState(longest > 0 ? written(email) : '')
  const [earlier, setEarlier] = useState(email.earlier)
  const [types, setTypes] = useState<Record<number, string>>({})
  const chosen = Object.values(types).some(Boolean)
  const tooLong = text.length > longest && longest > 0
  return (
    <Box data-testid="email-review" sx={{ mt: 5 }}>
      <Alert severity={email.senderIsContact ? 'info' : 'warning'} sx={{ mb: 5 }}>
        {email.senderIsContact
          ? `Sent by ${email.senderAddress}, a contact of this buyer, as the file says.`
          : `${email.senderAddress || 'The sender'} is not a contact of this buyer. Check who wrote this.`}{' '}
        A saved email proves nothing about who sent it.
      </Alert>
      {longest > 0 && (
        <>
          <Field
            label={textLabel}
            testId="email-text"
            multiline
            minRows={8}
            maxRows={18}
            error={tooLong}
            helperText={
              tooLong
                ? `${text.length} characters; at most ${longest} fit. Shorten it.`
                : 'Clear it to add only the files.'
            }
            value={text}
            disabled={busy}
            onChange={(e) => setText(e.target.value)}
          />
          {earlier && (
            <Button
              size="small"
              sx={{ ml: -2.5 }}
              onClick={() => {
                setText(`${text}\n\n${earlier}`)
                setEarlier('')
              }}
            >
              Add the earlier messages quoted below it
            </Button>
          )}
        </>
      )}
      {email.attachments.length > 0 && (
        <Box component="section" aria-label="Files in the email" sx={{ mt: 6 }}>
          <Typography variant="subtitle1" component="h3">
            Files in the email
          </Typography>
          <Box component="ul" sx={{ m: 0, p: 0, listStyle: 'none' }}>
            {email.attachments.map((a) => (
              <Box
                component="li"
                key={a.index}
                data-testid="email-attachment"
                sx={{
                  display: 'flex',
                  flexWrap: 'wrap',
                  alignItems: 'center',
                  gap: 3,
                  py: 3,
                  borderBottom: 1,
                  borderColor: 'divider',
                }}
              >
                <Typography
                  variant="body2"
                  sx={{ flex: '1 1 200px', minWidth: 0, overflowWrap: 'anywhere' }}
                >
                  {a.name}, {fileSize(a.sizeBytes)}
                </Typography>
                {a.refused ? (
                  <Typography variant="body2" color="textSecondary">
                    Cannot be added: {refusalText(a.refused)}
                  </Typography>
                ) : (
                  <QuietSelect
                    label={`Add ${a.name} as`}
                    testId={`email-attachment-${a.index}`}
                    any="Do not add"
                    options={TYPES}
                    value={types[a.index] ?? ''}
                    disabled={busy}
                    onChange={(type) => setTypes({ ...types, [a.index]: type })}
                  />
                )}
              </Box>
            ))}
          </Box>
        </Box>
      )}
      <Button
        variant="contained"
        data-testid="email-add"
        sx={{ mt: 6 }}
        disabled={busy || tooLong || (!text.trim() && !chosen)}
        onClick={() => onAdd(text.trim(), types)}
      >
        {busy ? 'Adding…' : 'Add to the case'}
      </Button>
    </Box>
  )
}
