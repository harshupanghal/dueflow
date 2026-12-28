import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import { useState } from 'react'
import type { ChangeEvent } from 'react'
import { api } from '../../api/client'
import type { components } from '../../api/schema'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'
import { SidePanel } from '../../components/SidePanel'
import { MailboxMessages } from './MailboxMessages'
import { EmailReview } from './EmailReview'
import { refusalText } from './labels'

export type EmailView = components['schemas']['EmailView']
type AddedFiles = components['schemas']['AddedFiles']

const NO_FILES: AddedFiles = { accepted: [], refused: [] }

interface Props {
  caseId: string
  textLabel: string
  longest: number
  /** Adds what was written; left out when the case takes no more text. */
  onAddText?: (text: string) => Promise<unknown>
  onDone: () => void
}

/** Opens a saved email and shows what is in it. Only what a person leaves chosen is added. */
export function EmailFileImport({ caseId, textLabel, longest, onAddText, onDone }: Props) {
  const { busy, error, run } = useAction()
  const [open, setOpen] = useState(false)
  const [file, setFile] = useState<File | null>(null)
  const [email, setEmail] = useState<EmailView | null>(null)
  const [refused, setRefused] = useState<string[]>([])

  function start() {
    setFile(null)
    setEmail(null)
    setRefused([])
    setOpen(true)
  }

  async function read(chosen: File) {
    setFile(chosen)
    setEmail(null)
    setRefused([])
    const form = new FormData()
    form.append('file', chosen)
    const found = await run(() => api.upload<EmailView>(`/v1/cases/${caseId}/email-file`, form))
    setEmail(found ?? null)
  }

  function addFiles(from: File, chosen: [string, string][]) {
    const form = new FormData()
    form.append('file', from)
    for (const [index, type] of chosen) {
      form.append('index', index)
      form.append('documentType', type)
    }
    return api.upload<AddedFiles>(`/v1/cases/${caseId}/email-file/documents`, form)
  }

  async function add(text: string, types: Record<number, string>) {
    const chosen = Object.entries(types).filter(([, type]) => type)
    // Files first: trying again after a failure cannot add one twice, but could add text twice.
    const added = await run(async () => {
      const files = chosen.length > 0 && file ? await addFiles(file, chosen) : NO_FILES
      if (text && onAddText) await onAddText(text)
      return files
    })
    if (!added) return
    onDone()
    if (added.refused.length === 0) return setOpen(false)
    // The rest is in the case already, so only the refusals stay on screen.
    setEmail(null)
    setRefused(added.refused.map((r) => `${r.name}: ${refusalText(r.reason)}`))
  }

  return (
    <>
      <Button data-testid="email-file-open" sx={{ ml: -4, mt: 4 }} onClick={start}>
        Read an email
      </Button>
      <SidePanel
        roomy
        open={open}
        title="Read an email"
        hint="Save the email from your mail program as an .eml file. Nothing is added until you say so."
        onClose={() => setOpen(false)}
      >
        <Field
          label="Email file"
          testId="email-file"
          type="file"
          disabled={busy}
          slotProps={{
            htmlInput: { 'data-testid': 'email-file', accept: '.eml,message/rfc822' },
            inputLabel: { shrink: true },
          }}
          onChange={(e: ChangeEvent<HTMLInputElement>) => {
            const chosen = e.target.files?.[0]
            if (chosen) void read(chosen)
          }}
        />
        <MailboxMessages caseId={caseId} busy={busy} onOpened={(opened) => void read(opened)} />
        <ErrorLine message={error} />
        {refused.map((r) => (
          <Alert key={r} severity="warning" role="alert" sx={{ mt: 3 }}>
            Not added. {r}
          </Alert>
        ))}
        {email && (
          <EmailReview
            key={file?.name}
            email={email}
            textLabel={textLabel}
            longest={onAddText ? longest : 0}
            busy={busy}
            onAdd={(text, types) => void add(text, types)}
          />
        )}
      </SidePanel>
    </>
  )
}
