import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { Link } from 'react-router-dom'
import { Panel } from '../../components/Panel'
import type { Repeat } from './types'
import { RECORD_PATHS, repeatText } from './words'

/** What went wrong in two or more records, most often first, with each of those records. */
export function RepeatsPanel({ repeats }: { repeats: Repeat[] }) {
  return (
    <Panel>
      <section aria-labelledby="repeats-title">
        <Typography id="repeats-title" variant="h6" component="h2" sx={{ mb: 2 }}>
          What keeps happening
        </Typography>
        {repeats.length === 0 ? (
          <Typography data-testid="repeats-none">
            No check, supplier or step has gone wrong twice so far.
          </Typography>
        ) : (
          <>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 4, maxWidth: '75ch' }}>
              Counted from what is recorded. A small number out of few says little yet.
            </Typography>
            <Box component="ul" sx={{ m: 0, p: 0, listStyle: 'none', display: 'grid', gap: 4 }}>
              {repeats.map((r) => (
                <Box
                  component="li"
                  key={`${r.kind} ${r.subject} ${r.who ?? ''}`}
                  data-testid="repeat"
                >
                  <Typography>{repeatText(r)}</Typography>
                  <Typography variant="body2" color="text.secondary">
                    {r.records.map((record, i) => (
                      <Box component="span" key={record.id + record.label}>
                        {i > 0 && ', '}
                        <Link to={`${RECORD_PATHS[record.type]}/${record.id}`}>{record.label}</Link>
                      </Box>
                    ))}
                  </Typography>
                </Box>
              ))}
            </Box>
          </>
        )}
      </section>
    </Panel>
  )
}
