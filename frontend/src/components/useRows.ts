import { useState } from 'react'
import type { ReactNode } from 'react'

export interface Column<T> {
  id: string
  header: string
  /** Figures line up on the right. */
  right?: boolean
  width?: number | string
  /** Leave the column out where there is no room: `phone` below 600px, `narrow` below 1280px. */
  hide?: 'phone' | 'narrow'
  /** What the column sorts by. Rows without a value always come last. */
  sortBy?: (row: T) => string | number | null
  cell: (row: T) => ReactNode
}

/** A named part of the rows, such as the late ones. */
export interface View<T> {
  id: string
  label: string
  match: (row: T) => boolean
}

export interface Sort {
  id: string
  down: boolean
}

interface Options<T> {
  rows: readonly T[]
  columns: Column<T>[]
  searchText?: (row: T) => string
  views?: View<T>[]
  pageSize: number
}

function sorted<T>(rows: T[], by: NonNullable<Column<T>['sortBy']>, down: boolean): T[] {
  return [...rows].sort((a, b) => {
    const [x, y] = [by(a), by(b)]
    if (x === null || y === null) return x === y ? 0 : x === null ? 1 : -1
    const order =
      typeof x === 'number' && typeof y === 'number'
        ? x - y
        : String(x).localeCompare(String(y), undefined, { numeric: true })
    return down ? -order : order
  })
}

/** Search, one named part, the order and the page of a list that is already loaded whole. */
export function useRows<T>({ rows, columns, searchText, views = [], pageSize }: Options<T>) {
  const [query, setQuery] = useState('')
  const [view, setView] = useState('')
  const [sort, setSort] = useState<Sort | null>(null)
  const [page, setPage] = useState(0)

  const wanted = query.trim().toLowerCase()
  const found =
    wanted && searchText
      ? rows.filter((r) => searchText(r).toLowerCase().includes(wanted))
      : [...rows]
  const chosen = views.find((v) => v.id === view)
  const kept = chosen ? found.filter(chosen.match) : found
  const by = columns.find((c) => c.id === sort?.id)?.sortBy
  const ordered = sort && by ? sorted(kept, by, sort.down) : kept
  const pages = Math.max(1, Math.ceil(ordered.length / pageSize))
  const at = Math.min(page, pages - 1)

  /** Anything that changes which rows are shown starts again at the first page. */
  const restart =
    <V>(set: (value: V) => void) =>
    (value: V) => {
      set(value)
      setPage(0)
    }

  return {
    query,
    setQuery: restart(setQuery),
    view,
    setView: restart(setView),
    views: views
      .map((v) => ({ id: v.id, label: v.label, count: found.filter(v.match).length }))
      .filter((v) => v.count > 0 || v.id === view),
    total: found.length,
    sort,
    sortOn: (id: string) =>
      restart(setSort)(
        sort?.id !== id ? { id, down: false } : sort.down ? null : { id, down: true },
      ),
    shown: ordered.slice(at * pageSize, (at + 1) * pageSize),
    count: ordered.length,
    first: at * pageSize,
    page: at,
    pages,
    setPage,
  }
}
