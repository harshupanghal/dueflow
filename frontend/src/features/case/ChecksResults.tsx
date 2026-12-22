import Box from '@mui/material/Box'
import Paper from '@mui/material/Paper'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import type { CaseException, CheckResult } from '../../api/types'
import { StatusChip } from '../../components/StatusChip'
import type { ChipKind } from '../../theme/tokens'
import { ExceptionResolution } from './ExceptionResolution'
import { labelFor, ruleLabel } from './labels'

const OUTCOMES: Record<string, [ChipKind, string]> = {
  pass: ['success', 'Pass'],
  fail: ['danger', 'Fail'],
  'cannot-determine': ['warning', 'Cannot determine'],
  review: ['warning', 'Needs review'],
}

const SEVERITIES: Record<string, [ChipKind, string]> = {
  high: ['danger', 'High'],
  medium: ['warning', 'Medium'],
  low: ['neutral', 'Low'],
}

export function ResultList({ results }: { results: CheckResult[] }) {
  return (
    <Stack component="ul" sx={{ listStyle: 'none', p: 0, my: 4 }}>
      {results.map((r) => {
        const [kind, label] = OUTCOMES[r.outcome] ?? ['neutral', r.outcome]
        return (
          <Stack
            component="li"
            direction="row"
            spacing={1}
            key={`${r.ruleId}-${r.lineRef}`}
            data-testid={`check-row-${r.lineRef ?? 'case'}`}
            sx={{ alignItems: 'center', gap: 2, py: 2, borderBottom: 1, borderColor: 'divider' }}
          >
            <span data-testid="check-outcome">
              <StatusChip kind={kind} label={label} />
            </span>
            <Typography variant="body2">
              {ruleLabel(r.ruleId)}
              {r.lineRef ? `, line ${r.lineRef}` : ''}
              {r.outcome !== 'pass' && r.comparedValues.difference !== undefined
                ? ` (difference ${r.comparedValues.difference})`
                : ''}
            </Typography>
          </Stack>
        )
      })}
    </Stack>
  )
}

interface ExceptionListProps {
  items: CaseException[]
  canResolve: boolean
  onChanged: () => void
}

export function ExceptionList({ items, canResolve, onChanged }: ExceptionListProps) {
  return (
    <Box
      sx={{
        display: 'grid',
        gap: 4,
        alignItems: 'start',
        gridTemplateColumns: 'minmax(0, 1fr)',
        my: 4,
      }}
    >
      {items.map((ex) => {
        const severity = ex.severity ? SEVERITIES[ex.severity] : undefined
        return (
          <Paper
            key={ex.exceptionId}
            variant="outlined"
            data-testid="exception"
            sx={{ p: 4, bgcolor: 'background.default' }}
          >
            <Stack direction="row" spacing={1} sx={{ alignItems: 'center', mb: 1 }}>
              {ex.issue && <Typography variant="subtitle2">{ex.issue}</Typography>}
              {severity && <StatusChip kind={severity[0]} label={severity[1]} />}
              {ex.status === 'addressed' && <StatusChip kind="info" label="Follow-up sent" />}
            </Stack>
            {ex.statements.map((s) => (
              <div key={s.text}>
                <Typography>{s.text}</Typography>
                <ul>
                  {s.sources.map((src) => (
                    <li key={`${src.documentId}-${src.page}-${src.quotedText}`}>
                      “{src.quotedText}” <small>page {src.page}</small>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
            {ex.unknowns && ex.unknowns.length > 0 && (
              <Typography variant="body2">
                Missing: {ex.unknowns.map(labelFor).join(', ')}
              </Typography>
            )}
            {ex.nextStep && (
              <Typography variant="body2" color="text.secondary">
                Next step: {ex.nextStep}
              </Typography>
            )}
            {ex.likelyOwner && (
              <Typography variant="body2" color="text.secondary">
                Likely owner: {ex.likelyOwner}
              </Typography>
            )}
            <ExceptionResolution exception={ex} canResolve={canResolve} onChanged={onChanged} />
          </Paper>
        )
      })}
    </Box>
  )
}
