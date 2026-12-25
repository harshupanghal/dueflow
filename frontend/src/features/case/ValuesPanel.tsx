import Button from '@mui/material/Button'
import Box from '@mui/material/Box'
import { useCallback, useEffect, useState } from 'react'
import { api } from '../../api/client'
import type { CaseSummary, ValueItem } from '../../api/types'
import { useAction } from '../../api/useAction'
import { EmptyState } from '../../components/EmptyState'
import { ErrorLine } from '../../components/Field'
import { SectionHeader } from '../../components/SectionHeader'
import { AddValueForm } from './AddValueForm'
import { LineMatches } from './LineMatches'
import { ValueGroups } from './ValueGroups'
import { CONFIRMED } from './ValueRow'
import type { SaveAction } from './ValueRow'

/** Bulk confirmation covers only proposals at or above this confidence (U6). */
const BULK_CONFIDENCE = 0.9

interface Props {
  caseData: CaseSummary
  onChanged: () => void
}

export function ValuesPanel({ caseData, onChanged }: Props) {
  const [items, setItems] = useState<ValueItem[]>([])
  const { busy, error, run } = useAction()
  const canEdit = caseData.allowedActions.includes('edit-values')

  const load = useCallback(async () => {
    const data = await api.get<{ items: ValueItem[] }>(`/v1/cases/${caseData.caseId}/values`)
    setItems(data.items)
  }, [caseData.caseId])

  useEffect(() => {
    load().catch(() => setItems([]))
  }, [load, caseData.state])

  const put = (item: ValueItem, action: SaveAction, value?: string) =>
    api.put(`/v1/cases/${caseData.caseId}/values/${item.fieldKey}`, {
      action,
      value: value ?? null,
      valueVersion: item.valueVersion,
    })

  async function apply(change: () => Promise<void>) {
    // A version conflict shows the server's plain message; the reload brings the newer value.
    try {
      await run(change)
    } finally {
      await load().catch(() => undefined)
      onChanged()
    }
  }

  const bulk = items.filter(
    (i) =>
      !CONFIRMED.has(i.status) &&
      i.moneyAffecting &&
      i.proposedValue !== null &&
      (i.confidence ?? 0) >= BULK_CONFIDENCE,
  )

  return (
    <section aria-labelledby="values-heading" data-testid="values-panel">
      <SectionHeader
        id="values-heading"
        underTab
        title="Extracted values"
        hint="Nothing read from a document counts until a person confirms it."
        action={
          canEdit &&
          bulk.length > 1 && (
            <Button
              variant="contained"
              data-testid="confirm-all-button"
              disabled={busy}
              onClick={() =>
                void apply(async () => {
                  for (const item of bulk) await put(item, 'confirm')
                })
              }
            >
              Confirm {bulk.length} values read with 90% confidence or more
            </Button>
          )
        }
      />
      <ErrorLine message={error} />
      {items.length === 0 ? (
        <Box sx={{ my: 4 }}>
          <EmptyState
            icon="file"
            testId="values-empty"
            title="No values yet."
            hint="Upload the documents and run extraction, or enter them by hand."
          />
        </Box>
      ) : (
        <ValueGroups
          items={items}
          canEdit={canEdit}
          busy={busy}
          onSave={(i, action, value) =>
            void apply(async () => {
              await put(i, action, value)
            })
          }
        />
      )}
      <LineMatches
        caseId={caseData.caseId}
        revision={items.map((i) => `${i.fieldKey}:${i.valueVersion}`).join()}
        canEdit={canEdit}
        onChanged={onChanged}
      />
      {canEdit && (
        <AddValueForm
          caseId={caseData.caseId}
          existing={new Set(items.map((i) => i.fieldKey))}
          onDone={() => {
            load().catch(() => undefined)
            onChanged()
          }}
        />
      )}
    </section>
  )
}
