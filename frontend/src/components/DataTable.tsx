import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import TableSortLabel from '@mui/material/TableSortLabel'
import { Icon } from './Icon'
import type { Column, Sort } from './useRows'

export interface TableProps<T> {
  label: string
  rows: readonly T[]
  columns: Column<T>[]
  rowKey: (row: T, index: number) => string
  rowTestId: string | ((row: T) => string)
  /** Where the row comes from, shown on hover. */
  rowTitle?: (row: T) => string
  sort?: Sort | null
  onSort?: (id: string) => void
}

const hidden = { phone: { xs: 'none', sm: 'table-cell' }, narrow: { xs: 'none', lg: 'table-cell' } }

const display = (hide?: 'phone' | 'narrow') => (hide ? { display: hidden[hide] } : {})

/** Rows of records, one line of thought each. On a wide screen the names of the columns stay in
 *  view; on a phone each row stacks, with the name of the column beside each value. */
export function DataTable<T>(props: TableProps<T>) {
  const { label, rows, columns, rowKey, rowTestId, rowTitle, sort, onSort } = props
  return (
    <TableContainer className="rows">
      <Table size="small" aria-label={label}>
        <TableHead>
          <TableRow>
            {columns.map((c) => {
              const by = sort?.id === c.id ? sort : null
              return (
                <TableCell
                  key={c.id}
                  align={c.right ? 'right' : undefined}
                  sortDirection={by ? (by.down ? 'desc' : 'asc') : false}
                  sx={{ width: c.width, ...display(c.hide) }}
                >
                  {c.sortBy && onSort ? (
                    <TableSortLabel
                      active={by !== null}
                      direction={by?.down ? 'desc' : 'asc'}
                      onClick={() => onSort(c.id)}
                      IconComponent={() => (
                        <Icon
                          name={by ? (by.down ? 'down' : 'up') : 'sort'}
                          sx={{
                            fontSize: 14,
                            mx: 1,
                            color: by ? 'primary.main' : 'text.secondary',
                          }}
                        />
                      )}
                    >
                      {c.header}
                    </TableSortLabel>
                  ) : (
                    c.header
                  )}
                </TableCell>
              )
            })}
          </TableRow>
        </TableHead>
        <TableBody>
          {rows.map((row, i) => (
            <TableRow
              key={rowKey(row, i)}
              hover
              title={rowTitle?.(row)}
              data-testid={typeof rowTestId === 'string' ? rowTestId : rowTestId(row)}
            >
              {columns.map((c) => (
                <TableCell
                  key={c.id}
                  align={c.right ? 'right' : undefined}
                  data-label={c.header}
                  className={c.hide === 'phone' ? 'wide-only' : undefined}
                  sx={c.hide === 'narrow' ? display(c.hide) : undefined}
                >
                  {c.cell(row)}
                </TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}
