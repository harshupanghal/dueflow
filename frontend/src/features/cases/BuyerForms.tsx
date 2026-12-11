import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../../api/client'
import type { Buyer, Contact } from '../../api/types'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'
import { BuyerList } from './BuyerList'

export function BuyerForms({ buyers, onChanged }: { buyers: Buyer[]; onChanged: () => void }) {
  const buyerAction = useAction()
  const contactAction = useAction()
  const [adding, setAdding] = useState<'buyer' | 'contact' | null>(null)
  const [name, setName] = useState('')
  const [buyerId, setBuyerId] = useState('')
  const [contactName, setContactName] = useState('')
  const [contactEmail, setContactEmail] = useState('')

  async function addBuyer(e: FormEvent) {
    e.preventDefault()
    const created = await buyerAction.run(() => api.post<Buyer>('/v1/buyers', { name }))
    if (created) {
      setName('')
      onChanged()
    }
  }

  async function addContact(e: FormEvent) {
    e.preventDefault()
    const created = await contactAction.run(() =>
      api.post<Contact>(`/v1/buyers/${buyerId}/contacts`, {
        name: contactName,
        email: contactEmail,
      }),
    )
    if (created) {
      setContactName('')
      setContactEmail('')
      onChanged()
    }
  }

  return (
    <section aria-labelledby="buyers-heading">
      <Typography id="buyers-heading" variant="h6" component="h2">
        Buyers and contacts
      </Typography>
      <BuyerList buyers={buyers} />
      <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 2 }}>
        {(['buyer', 'contact'] as const).map((kind) => (
          <Button
            key={kind}
            variant="outlined"
            size="small"
            data-testid={`show-${kind}-form`}
            aria-expanded={adding === kind}
            disabled={kind === 'contact' && buyers.length === 0}
            onClick={() => setAdding(adding === kind ? null : kind)}
          >
            New {kind}
          </Button>
        ))}
      </Box>
      <Box
        component="form"
        hidden={adding !== 'buyer'}
        onSubmit={(e: FormEvent) => void addBuyer(e)}
        data-testid="buyer-form"
        sx={{ mt: 3 }}
      >
        <Field
          label="Buyer name"
          testId="buyer-name"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <ErrorLine message={buyerAction.error} />
        <Button
          type="submit"
          variant="outlined"
          data-testid="buyer-submit"
          sx={{ mt: 2 }}
          disabled={buyerAction.busy || name.trim() === ''}
        >
          Add buyer
        </Button>
      </Box>
      <Box
        component="form"
        hidden={adding !== 'contact'}
        onSubmit={(e: FormEvent) => void addContact(e)}
        data-testid="contact-form"
        sx={{ mt: 3 }}
      >
        <Typography variant="body2" color="text.secondary">
          Add the person who receives messages.
        </Typography>
        <Field
          select
          label="Buyer"
          testId="contact-buyer"
          value={buyerId}
          onChange={(e) => setBuyerId(e.target.value)}
        >
          <option value="">Choose a buyer</option>
          {buyers.map((b) => (
            <option key={b.buyerId} value={b.buyerId}>
              {b.name}
            </option>
          ))}
        </Field>
        <Field
          label="Contact name"
          testId="contact-name"
          value={contactName}
          onChange={(e) => setContactName(e.target.value)}
        />
        <Field
          label="Contact email"
          testId="contact-email"
          type="email"
          value={contactEmail}
          onChange={(e) => setContactEmail(e.target.value)}
        />
        <ErrorLine message={contactAction.error} />
        <Button
          type="submit"
          variant="outlined"
          data-testid="contact-submit"
          sx={{ mt: 2 }}
          disabled={
            contactAction.busy || buyerId === '' || contactName.trim() === '' || contactEmail === ''
          }
        >
          Add contact
        </Button>
      </Box>
    </section>
  )
}
