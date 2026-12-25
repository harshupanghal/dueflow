import Box from '@mui/material/Box'
import Tab from '@mui/material/Tab'
import Tabs from '@mui/material/Tabs'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { DataTable } from '../../components/DataTable'
import { sampleColumns } from './sampleColumns'
import { SAMPLES } from './samples'

/** The product's own lists behind the questions people ask, with made-up rows. */
export function ProductPreview() {
  const [open, setOpen] = useState(SAMPLES[0].id)
  const sample = SAMPLES.find((s) => s.id === open) ?? SAMPLES[0]
  return (
    <Box
      component="figure"
      sx={{
        m: 0,
        bgcolor: 'background.paper',
        color: 'text.primary',
        borderRadius: 3,
        boxShadow: '0 24px 64px -24px rgba(14, 27, 51, 0.45)',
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
        role="tabpanel"
        id="sample-panel"
        aria-labelledby={`sample-tab-${sample.id}`}
        sx={{ px: { xs: 4, sm: 8 }, pt: 6, pb: 4, minHeight: { md: 372 } }}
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
        <Typography
          component="figcaption"
          variant="caption"
          color="textSecondary"
          sx={{ display: 'block', mt: 4 }}
        >
          Sample data
        </Typography>
      </Box>
    </Box>
  )
}
