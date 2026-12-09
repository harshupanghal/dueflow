import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, errorText } from '../api/client'
import { useAction } from '../api/useAction'
import { ErrorLine, Field } from '../components/Field'
import type { Buyer, CaseSummary, Contact } from '../api/types'

function BuyerQuickAdd({ buyers, onChanged }: { buyers: Buyer[]; onChanged: () => void }) {
  const buyerAction = useAction()
  const contactAction = useAction()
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
      <h2 id="buyers-heading">Buyers and contacts</h2>
      <form onSubmit={(e) => void addBuyer(e)} data-testid="buyer-form">
        <Field
          label="Buyer name"
          testId="buyer-name"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <ErrorLine message={buyerAction.error} />
        <button
          type="submit"
          data-testid="buyer-submit"
          disabled={buyerAction.busy || name.trim() === ''}
        >
          Add buyer
        </button>
      </form>
      <form onSubmit={(e) => void addContact(e)} data-testid="contact-form">
        <label htmlFor="contact-buyer">Buyer</label>{' '}
        <select
          id="contact-buyer"
          data-testid="contact-buyer"
          value={buyerId}
          onChange={(e) => setBuyerId(e.target.value)}
        >
          <option value="">Choose a buyer</option>
          {buyers.map((b) => (
            <option key={b.buyerId} value={b.buyerId}>
              {b.name}
            </option>
          ))}
        </select>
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
        <button
          type="submit"
          data-testid="contact-submit"
          disabled={
            contactAction.busy || buyerId === '' || contactName.trim() === '' || contactEmail === ''
          }
        >
          Add contact
        </button>
      </form>
    </section>
  )
}

function NewCase({ buyers }: { buyers: Buyer[] }) {
  const navigate = useNavigate()
  const { busy, error, run } = useAction()
  const [buyerId, setBuyerId] = useState('')
  const [poReference, setPoReference] = useState('')
  const [invoiceNumber, setInvoiceNumber] = useState('')

  async function submit(e: FormEvent) {
    e.preventDefault()
    const created = await run(() =>
      api.post<CaseSummary>('/v1/cases', {
        buyerId,
        poReference,
        ...(invoiceNumber.trim() ? { invoiceNumber } : {}),
      }),
    )
    if (created) navigate(`/cases/${created.caseId}`)
  }

  return (
    <form onSubmit={(e) => void submit(e)} data-testid="new-case-form">
      <h2>New case</h2>
      <label htmlFor="case-buyer">Buyer</label>{' '}
      <select
        id="case-buyer"
        data-testid="case-buyer"
        value={buyerId}
        onChange={(e) => setBuyerId(e.target.value)}
      >
        <option value="">Choose a buyer</option>
        {buyers.map((b) => (
          <option key={b.buyerId} value={b.buyerId}>
            {b.name}
          </option>
        ))}
      </select>
      <Field
        label="PO reference"
        testId="case-po"
        value={poReference}
        onChange={(e) => setPoReference(e.target.value)}
      />
      <Field
        label="Invoice number (optional)"
        testId="case-invoice"
        value={invoiceNumber}
        onChange={(e) => setInvoiceNumber(e.target.value)}
      />
      <ErrorLine message={error} />
      <button
        type="submit"
        data-testid="case-submit"
        disabled={busy || buyerId === '' || poReference.trim() === ''}
      >
        Create case
      </button>
    </form>
  )
}

export default function CasesPage() {
  const [cases, setCases] = useState<CaseSummary[]>([])
  const [buyers, setBuyers] = useState<Buyer[]>([])
  const [error, setError] = useState<string | null>(null)

  const loadBuyers = useCallback(() => {
    api
      .get<{ items: Buyer[] }>('/v1/buyers')
      .then((d) => setBuyers(d.items))
      .catch((e) => setError(errorText(e)))
  }, [])

  useEffect(() => {
    api
      .get<{ items: CaseSummary[] }>('/v1/cases')
      .then((d) => setCases(d.items))
      .catch((e) => setError(errorText(e)))
    loadBuyers()
  }, [loadBuyers])

  return (
    <div>
      <h1>Cases</h1>
      <ErrorLine message={error} />
      {cases.length === 0 ? (
        <p data-testid="cases-empty">No cases yet. Add a buyer, then create your first case.</p>
      ) : (
        <ul>
          {cases.map((c) => (
            <li key={c.caseId} data-testid={`case-item-${c.caseNumber}`}>
              <Link to={`/cases/${c.caseId}`}>{c.caseNumber}</Link> PO {c.poReference}:{' '}
              {c.state.replace(/-/g, ' ')}
            </li>
          ))}
        </ul>
      )}
      <BuyerQuickAdd buyers={buyers} onChanged={loadBuyers} />
      <NewCase buyers={buyers} />
    </div>
  )
}
