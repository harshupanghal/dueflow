import { useState } from 'react'
import { api } from '../../api/client'
import type { components } from '../../api/schema'
import type { Connections } from '../../api/useConnections'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'
import { QuietButton } from '../../components/QuietButton'

type Companies = components['schemas']['Companies']['companies']

/** One Zoho account can hold several companies; this is where another one is chosen. */
export function ZohoCompanyChoice(props: {
  current: string
  onChanged: (view: Connections) => void
}) {
  const { busy, error, run } = useAction()
  const [companies, setCompanies] = useState<Companies | null>(null)

  async function load() {
    const found = await run(() =>
      api.get<{ companies: Companies }>('/v1/connections/zoho/organisations'),
    )
    if (found) setCompanies(found.companies)
  }

  async function choose(organisationId: string) {
    const view = await run(() =>
      api.put<Connections>('/v1/connections/zoho/organisation', { organisationId }),
    )
    if (!view) return
    setCompanies(null)
    props.onChanged(view)
  }

  return (
    <>
      {companies === null ? (
        <QuietButton sx={{ ml: -2 }} disabled={busy} onClick={() => void load()}>
          Use another company
        </QuietButton>
      ) : (
        <Field
          select
          label="Company in Zoho Books"
          testId="zoho-company-choice"
          value={companies.find((c) => c.name === props.current)?.organisationId ?? ''}
          disabled={busy}
          onChange={(e) => void choose(e.target.value)}
        >
          {companies.map((c) => (
            <option key={c.organisationId} value={c.organisationId}>
              {c.name}
            </option>
          ))}
        </Field>
      )}
      <ErrorLine message={error} />
    </>
  )
}
