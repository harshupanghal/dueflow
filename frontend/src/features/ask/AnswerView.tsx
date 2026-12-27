import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { Link } from 'react-router-dom'
import { DataTable } from '../../components/DataTable'
import { money } from '../../components/money'
import { reasonText } from '../../components/orderReasons'
import { standingLabel } from '../../components/recordWords'
import { RowLink } from '../../components/RowLink'
import type { Column } from '../../components/useRows'
import type { Answer, AnswerRow } from './types'

const PATHS: Record<AnswerRow['type'], (id: string) => string> = {
  case: (id) => `/cases/${id}`,
  order: (id) => `/orders/${id}`,
  purchase: (id) => `/procurement/${id}`,
  statement: (id) => `/payments/${id}`,
  record: () => '/records',
  buyer: () => '/overview?part=customers',
  stock: () => '/stock',
}

function detail(row: AnswerRow) {
  if (row.standing) return standingLabel(row.standing).label
  if (row.reasons && row.reasons.length > 0) return row.reasons.map(reasonText).join('. ')
  return row.note
}

/** The answer in a sentence, what it does not cover, and the records it was read from. */
export function AnswerView({ answer }: { answer: Answer }) {
  const { sentence, notes, rows, total, page } = answer
  const columns: Column<AnswerRow>[] = [
    {
      id: 'record',
      header: 'Record',
      width: '34%',
      cell: (r) => (
        <RowLink to={PATHS[r.type](r.id)} detail={r.who}>
          {r.label}
        </RowLink>
      ),
    },
    { id: 'detail', header: 'What is recorded', cell: detail },
  ]
  if (rows.some((r) => r.value))
    columns.push({
      id: 'value',
      header: rows.some((r) => r.unit) ? 'Figure' : 'Amount',
      right: true,
      cell: (r) => r.value && (r.unit ? `${r.value} ${r.unit}` : money(r.value)),
    })
  return (
    <Box data-testid="answer" sx={{ mt: 8 }}>
      <Typography variant="h6" component="h2" sx={{ maxWidth: '60ch' }}>
        {sentence}
      </Typography>
      {notes.map((note) => (
        <Typography key={note} variant="body2" color="textSecondary" sx={{ mt: 1 }}>
          {note}
        </Typography>
      ))}
      {rows.length > 0 && (
        <Box sx={{ mt: 5 }}>
          <DataTable
            label="Records behind the answer"
            rows={rows}
            columns={columns}
            rowKey={(r, i) => `${r.type} ${r.id} ${i}`}
            rowTestId="answer-row"
          />
        </Box>
      )}
      <Typography variant="body2" sx={{ mt: 3 }}>
        {total > rows.length && `The first ${rows.length} of ${total}. `}
        <Link to={page}>Open the page this comes from</Link>
      </Typography>
    </Box>
  )
}
