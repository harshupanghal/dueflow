import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { Link } from 'react-router-dom'
import { EmptyState } from '../../components/EmptyState'
import { StackBar } from '../../components/StackBar'
import { neutrals, series } from '../../theme/tokens'
import type { Repeat } from './types'
import { RECORD_PATHS, repeatText } from './words'

/** What went wrong in two or more records, most often first, with each of those records. */
export function RepeatsPanel({ repeats }: { repeats: Repeat[] }) {
  if (repeats.length === 0)
    return (
      <EmptyState
        icon="success"
        testId="repeats-none"
        title="No check, supplier or step has gone wrong twice so far."
      />
    )
  return (
    <section aria-label="What keeps happening">
      <Typography variant="body2" color="textSecondary" sx={{ mb: 5, maxWidth: '75ch' }}>
        Counted from what is recorded. A small number out of few says little yet.
      </Typography>
      <Box component="ul" sx={{ m: 0, p: 0, listStyle: 'none' }}>
        {repeats.map((r) => (
          <Box
            component="li"
            key={`${r.kind} ${r.subject} ${r.who ?? ''}`}
            data-testid="repeat"
            sx={{
              display: 'grid',
              gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: 'minmax(0, 1fr) 220px' },
              columnGap: 12,
              rowGap: 3,
              alignItems: 'center',
              py: 4,
              borderTop: 1,
              borderColor: 'divider',
            }}
          >
            <div>
              <Typography variant="subtitle1" component="h2" sx={{ fontWeight: 500 }}>
                {repeatText(r)}
              </Typography>
              <Typography variant="body2" color="textSecondary">
                {r.records.map((record, i) => (
                  <Box component="span" key={record.id + record.label}>
                    {i > 0 && ', '}
                    <Link to={`${RECORD_PATHS[record.type]}/${record.id}`}>{record.label}</Link>
                  </Box>
                ))}
              </Typography>
            </div>
            <StackBar
              parts={[
                { label: 'Went wrong', value: String(r.count), color: series.held },
                { label: 'Did not', value: String(r.outOf - r.count), color: neutrals.hairline },
              ]}
            />
          </Box>
        ))}
      </Box>
    </section>
  )
}
