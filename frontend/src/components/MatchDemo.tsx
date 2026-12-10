import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { chips, neutrals } from '../theme/tokens'
import { StatusChip } from './StatusChip'

const DOCS = [
  { name: 'Purchase order', quantity: '100', differs: false },
  { name: 'Delivery challan', quantity: '100', differs: false },
  { name: 'Invoice', quantity: '120', differs: true },
]

// One quiet moment: the figure that disagrees gets marked. Visible without motion too.
const mark = {
  '@keyframes mark': { from: { backgroundSize: '0% 100%' }, to: { backgroundSize: '100% 100%' } },
  backgroundImage: `linear-gradient(${chips.danger.background}, ${chips.danger.background})`,
  backgroundRepeat: 'no-repeat',
  backgroundSize: '100% 100%',
  color: chips.danger.text,
  animation: 'mark 700ms cubic-bezier(0.16, 1, 0.3, 1) 500ms backwards',
  '@media (prefers-reduced-motion: reduce)': { animation: 'none' },
}

/** A worked example of one case, with made-up data and labelled as such. */
export function MatchDemo() {
  return (
    <Box component="figure" sx={{ m: 0, width: '100%', maxWidth: 480 }}>
      <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 2 }}>
        {DOCS.map((doc) => (
          <Box
            key={doc.name}
            sx={{
              bgcolor: neutrals.paper,
              color: neutrals.textPrimary,
              borderRadius: 2,
              p: 3,
              boxShadow: '0 6px 20px rgba(10, 20, 45, 0.16)',
            }}
          >
            <Typography
              variant="caption"
              component="p"
              color={neutrals.textSecondary}
              sx={{ minHeight: { xs: 40, sm: 0 }, lineHeight: 1.3 }}
            >
              {doc.name}
            </Typography>
            <Typography
              variant="caption"
              component="p"
              color={neutrals.textSecondary}
              sx={{ mt: 2 }}
            >
              Line 1 quantity
            </Typography>
            <Typography
              variant="h4"
              component="p"
              sx={{
                display: 'inline-block',
                px: 1,
                mx: -1,
                borderRadius: 1,
                ...(doc.differs && mark),
              }}
            >
              {doc.quantity}
            </Typography>
          </Box>
        ))}
      </Box>
      <Box
        sx={{
          bgcolor: neutrals.paper,
          color: neutrals.textPrimary,
          borderRadius: 2,
          p: 4,
          mt: 2,
          boxShadow: '0 12px 32px rgba(10, 20, 45, 0.18)',
        }}
      >
        <StatusChip kind="danger" label="Invoice is 20 units over" />
        <Typography variant="body2" sx={{ mt: 2 }}>
          “Qty: 100”{' '}
          <Box component="span" sx={{ color: neutrals.textSecondary }}>
            purchase order, page 1
          </Box>
        </Typography>
        <Typography variant="body2">
          “Qty: 120”{' '}
          <Box component="span" sx={{ color: neutrals.textSecondary }}>
            invoice, page 1
          </Box>
        </Typography>
        <Typography variant="body2" sx={{ mt: 2, fontWeight: 600 }}>
          Next: ask the buyer which quantity is right. The Owner approves before it is sent.
        </Typography>
      </Box>
      <Typography
        component="figcaption"
        variant="caption"
        sx={{ display: 'block', mt: 2, opacity: 0.85 }}
      >
        Sample data
      </Typography>
    </Box>
  )
}
