import Box from '@mui/material/Box'
import Tab from '@mui/material/Tab'
import Tabs from '@mui/material/Tabs'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { DataTable } from '../../components/DataTable'
import { EASE } from './layout'
import { sampleColumns } from './sampleColumns'
import { SAMPLES } from './samples'
import { useOnScreen } from './useMotion'

// The answer arrives as a list does: row after row, then the bars fill.
const arrive = {
  '@keyframes row': { from: { opacity: 0, transform: 'translateX(-14px)' } },
  '@keyframes fill': { from: { clipPath: 'inset(0 100% 0 0)' }, to: { clipPath: 'inset(0)' } },
  '& tbody tr': { animation: `row 420ms ${EASE} backwards` },
  '& tbody [role="img"]': { animation: `fill 900ms ${EASE} 260ms backwards` },
  ...Object.fromEntries(
    [1, 2, 3, 4].map((n) => [
      `& tbody tr:nth-of-type(${n})`,
      { animationDelay: `${(n - 1) * 60}ms` },
    ]),
  ),
  '@media (prefers-reduced-motion: reduce)': {
    '& tbody tr, & tbody [role="img"]': { animation: 'none' },
  },
}

/** The product's own lists behind the questions people ask. */
export function ProductPreview() {
  const [ref, seen] = useOnScreen<HTMLDivElement>('0px 0px -30% 0px')
  const [open, setOpen] = useState(SAMPLES[0].id)
  const sample = SAMPLES.find((s) => s.id === open) ?? SAMPLES[0]
  return (
    <Box
      ref={ref}
      sx={{
        // The rows wait for the reader.
        '& tbody tr, & tbody [role="img"]': { animationPlayState: seen ? 'running' : 'paused' },
        bgcolor: 'background.paper',
        borderRadius: 3,
        boxShadow: '0 24px 56px -32px rgba(14, 27, 51, 0.35)',
        overflow: 'hidden',
      }}
    >
      <Tabs
        value={open}
        onChange={(_, id: string) => setOpen(id)}
        variant="scrollable"
        allowScrollButtonsMobile
        aria-label="Questions DueFlow answers"
        sx={{ px: { xs: 2, sm: 8 }, pt: 2, borderBottom: 1, borderColor: 'divider' }}
      >
        {SAMPLES.map((s) => (
          <Tab
            key={s.id}
            value={s.id}
            label={s.question}
            id={`sample-tab-${s.id}`}
            aria-controls="sample-panel"
          />
        ))}
      </Tabs>
      <Box
        key={sample.id}
        role="tabpanel"
        id="sample-panel"
        aria-labelledby={`sample-tab-${sample.id}`}
        sx={{ px: { xs: 4, sm: 8 }, pt: 6, pb: 6, minHeight: { md: 372 }, ...arrive }}
      >
        <Typography color="textSecondary" sx={{ mb: 4, maxWidth: '75ch' }}>
          {sample.answer}
        </Typography>
        <DataTable
          label={sample.question}
          rows={sample.rows}
          columns={sampleColumns(sample)}
          rowKey={(r) => r.name}
          rowTestId="sample-row"
        />
      </Box>
    </Box>
  )
}
