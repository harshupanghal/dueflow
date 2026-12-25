import Box from '@mui/material/Box'
import type { ReactNode } from 'react'
import { DataTable } from './DataTable'
import type { TableProps } from './DataTable'
import { EmptyState } from './EmptyState'
import { Pager } from './Pager'
import { SearchField } from './SearchField'
import { useRows } from './useRows'
import type { View } from './useRows'
import { ViewFilter } from './ViewFilter'

interface Props<T> extends Omit<TableProps<T>, 'sort' | 'onSort'> {
  search?: { hint: string; text: (row: T) => string }
  views?: View<T>[]
  /** Filters the page itself keeps, shown in place of the parts. */
  filters?: ReactNode
  /** Beside the search, such as a download. */
  actions?: ReactNode
  pageSize?: number
}

// A handful of rows is read at a glance; tools to find one would only be in the way.
const WORTH_SEARCHING = 8

/** A list a person works from: find, narrow, order and leaf through it, then open a row. */
export function Records<T>({ search, views, filters, actions, pageSize = 20, ...table }: Props<T>) {
  const { rows, columns } = table
  const list = useRows({ rows, columns, searchText: search?.text, views, pageSize })
  const many = rows.length > WORTH_SEARCHING
  const parts = many && (list.views.length > 1 || list.view) && (
    <ViewFilter
      label={`Parts of ${table.label.toLowerCase()}`}
      total={list.total}
      options={list.views}
      value={list.view}
      onChange={list.setView}
    />
  )
  const find = many && search && (
    <SearchField hint={search.hint} value={list.query} onChange={list.setQuery} testId="search" />
  )
  return (
    <div>
      {(filters || parts || find || actions) && (
        <Box
          sx={{ display: 'flex', flexWrap: 'wrap', alignItems: 'flex-start', gap: 3, mb: 4 }}
          role="group"
          aria-label={`Find in ${table.label.toLowerCase()}`}
        >
          {(filters || parts) && (
            <Box sx={{ flex: '1 1 320px', minWidth: 0 }}>{filters || parts}</Box>
          )}
          <Box
            sx={{
              ml: { sm: 'auto' },
              display: 'flex',
              flexWrap: 'wrap',
              alignItems: 'center',
              gap: 3,
              width: { xs: '100%', sm: 'auto' },
            }}
          >
            {find}
            {actions}
          </Box>
        </Box>
      )}
      {rows.length === 0 ? null : list.count === 0 ? (
        <EmptyState
          icon="search"
          testId="nothing-matches"
          title="Nothing matches."
          hint="Try fewer words, or show all of them."
        />
      ) : (
        <DataTable
          {...table}
          rows={list.shown}
          sort={list.sort}
          onSort={many ? list.sortOn : undefined}
        />
      )}
      <Pager {...list} shownCount={list.shown.length} />
    </div>
  )
}
