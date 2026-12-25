import { useCallback, useRef, useState } from 'react'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { lineCsv } from './lineCsv'
import type { DraftRow, RowField } from './lineCsv'
import type { LineDraft } from './types'

const isPage = (file: File) =>
  /^(application\/pdf|image\/)/.test(file.type) || /\.(pdf|png|jpe?g)$/i.test(file.name)

/** The lines of a PDF or scan, read by the server and then corrected here. A CSV needs none of
 *  this and is sent as it is. */
export function useLineDraft() {
  const { busy, error, run, clear } = useAction()
  const [draft, setDraft] = useState<LineDraft | null>(null)
  const [rows, setRows] = useState<DraftRow[]>([])
  const [needed, setNeeded] = useState(false)
  const latest = useRef<File | null>(null)

  async function read(file: File | null) {
    latest.current = file
    setDraft(null)
    clear()
    const page = file !== null && isPage(file)
    setNeeded(page)
    if (!page) return
    const form = new FormData()
    form.set('file', file)
    const found = await run(() => api.upload<LineDraft>('/v1/procurement/line-drafts', form))
    if (!found || latest.current !== file) return
    setDraft(found)
    setRows(found.lines)
  }

  const change = useCallback(
    (at: number, field: RowField, value: string) =>
      setRows((now) => now.map((row, i) => (i === at ? { ...row, [field]: value } : row))),
    [],
  )
  const remove = useCallback((at: number) => setRows((now) => now.filter((_, i) => i !== at)), [])

  return {
    draft,
    rows,
    error,
    reading: busy,
    waiting: needed && (!draft || rows.length === 0),
    read,
    change,
    remove,
    checked: () => (draft ? lineCsv(rows, draft.fileName) : null),
  }
}
