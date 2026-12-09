import { useCallback, useEffect, useState } from 'react'
import { api } from '../api/client'
import { useAction } from '../api/useAction'
import { ErrorLine } from '../components/Field'
import type { CaseSummary, ValueItem } from '../api/types'

const CONFIRMED = new Set(['confirmed', 'corrected', 'entered'])

export function labelFor(fieldKey: string): string {
  const parts = fieldKey.split('.')
  const doc = parts[0] === 'po' ? 'PO' : parts[0] === 'invoice' ? 'Invoice' : parts[0]
  const rest = parts.slice(1).map((p) => (p === 'line' ? 'line' : p))
  return [doc, ...rest].join(' ')
}

function StatusBadge({ status }: { status: string }) {
  const text = status === 'unresolved' ? 'Unresolved' : status[0].toUpperCase() + status.slice(1)
  return (
    <span data-testid="value-status" style={{ border: '1px solid #888', padding: '0 6px' }}>
      {text}
    </span>
  )
}

interface RowProps {
  item: ValueItem
  canEdit: boolean
  busy: boolean
  onSave: (item: ValueItem, action: 'confirm' | 'correct' | 'enter', value?: string) => void
}

function ValueRow({ item, canEdit, busy, onSave }: RowProps) {
  const [text, setText] = useState('')
  const confirmed = CONFIRMED.has(item.status)
  const unresolved = item.status === 'unresolved' || item.proposedValue === null
  const testKey = item.fieldKey
  return (
    <li data-testid={`value-row-${testKey}`} style={{ marginBottom: 12 }}>
      <strong>{labelFor(item.fieldKey)}</strong> <StatusBadge status={item.status} />
      {confirmed ? (
        <p data-testid={`value-current-${testKey}`}>Value: {item.currentValue}</p>
      ) : unresolved ? (
        <p data-testid={`value-unresolved-${testKey}`}>
          Unresolved: we could not read this reliably. Enter it from the document.
        </p>
      ) : (
        <p data-testid={`value-proposed-${testKey}`}>
          Proposed, not confirmed: {item.proposedValue}
          {item.confidence !== null && ` (confidence ${Math.round(item.confidence * 100)}%)`}
        </p>
      )}
      {item.source && (
        <blockquote data-testid={`value-source-${testKey}`} style={{ margin: '4px 0' }}>
          “{item.source.quotedText}” <small>page {item.source.page}</small>
        </blockquote>
      )}
      {canEdit && (
        <div>
          {!confirmed && !unresolved && (
            <button
              type="button"
              data-testid={`value-confirm-${testKey}`}
              disabled={busy}
              onClick={() => onSave(item, 'confirm')}
            >
              Confirm
            </button>
          )}{' '}
          <label>
            <span className="sr-only">{unresolved ? 'Enter value' : 'Correct value'} </span>
            <input
              data-testid={`value-input-${testKey}`}
              value={text}
              onChange={(e) => setText(e.target.value)}
              aria-label={`${unresolved ? 'Enter' : 'Correct'} ${labelFor(item.fieldKey)}`}
            />
          </label>{' '}
          <button
            type="button"
            data-testid={`value-save-${testKey}`}
            disabled={busy || text.trim() === ''}
            onClick={() => onSave(item, unresolved ? 'enter' : 'correct', text.trim())}
          >
            {unresolved ? 'Enter' : 'Correct'}
          </button>
        </div>
      )}
    </li>
  )
}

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

  async function save(item: ValueItem, action: 'confirm' | 'correct' | 'enter', value?: string) {
    // A version conflict shows the server's plain message; the reload below brings the newer value.
    try {
      await run(async () => {
        await api.put(`/v1/cases/${caseData.caseId}/values/${item.fieldKey}`, {
          action,
          value: value ?? null,
          valueVersion: item.valueVersion,
        })
      })
    } finally {
      await load().catch(() => undefined)
      onChanged()
    }
  }

  return (
    <section aria-labelledby="values-heading" data-testid="values-panel">
      <h2 id="values-heading">Extracted values</h2>
      {items.length === 0 ? (
        <p data-testid="values-empty">No values yet. Upload both documents and run extraction.</p>
      ) : (
        <ul style={{ listStyle: 'none', padding: 0 }}>
          {items.map((item) => (
            <ValueRow
              key={item.fieldKey}
              item={item}
              canEdit={canEdit}
              busy={busy}
              onSave={(i, a, v) => void save(i, a, v)}
            />
          ))}
        </ul>
      )}
      <ErrorLine message={error} />
    </section>
  )
}
