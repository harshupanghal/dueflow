import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { ReactNode } from 'react'
import { count } from '../../components/count'
import { DataRegion } from '../../components/DataRegion'
import { day } from '../../components/day'
import { QuietSelect } from '../../components/QuietSelect'
import type { Patterns, PeriodName } from './types'
import type { usePatterns } from './usePatterns'
import { PERIODS } from './words'

interface Props {
  patterns: ReturnType<typeof usePatterns>
  children: (patterns: Patterns) => ReactNode
}

/** One view of the recorded history, once it is read, and the period it is about. */
export function PatternsRegion({ patterns, children }: Props) {
  const { state, data, error, reload, period, setPeriod } = patterns
  return (
    <>
      <Box
        sx={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 4, rowGap: 2, mb: 7 }}
      >
        <QuietSelect
          label="Period"
          testId="period"
          value={period}
          onChange={(value) => setPeriod(value as PeriodName)}
          options={PERIODS}
        />
        {data && <Days patterns={data} />}
      </Box>
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        {data && children(data)}
      </DataRegion>
    </>
  )
}

function Days({ patterns: { period, undated } }: { patterns: Patterns }) {
  if (!period.first || !period.last) return null
  return (
    <Typography variant="body2" color="textSecondary" data-testid="period-days">
      {day(period.first)} to {day(period.last)}.
      {undated > 0 &&
        ` ${count(undated, 'case')} without a confirmed invoice date ${undated === 1 ? 'is' : 'are'} not in it.`}
    </Typography>
  )
}
