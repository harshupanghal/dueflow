import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { Icon } from '../../components/Icon'
import { StatusChip } from '../../components/StatusChip'
import { chips, neutrals, primary } from '../../theme/tokens'
import { ROWS } from './paperCases'
import type { PaperCase } from './paperCases'

const ROW = 52
const HEAD = 46
const EASE = 'cubic-bezier(0.16, 1, 0.3, 1)'
const TILT = [-1.6, 0.8, 1.8]
const sheet = { bgcolor: neutrals.paper, color: neutrals.textPrimary, borderRadius: 1.5 } as const

/** The papers side by side, read as far as `step`, and the answer once they disagree. */
export function Papers({ paper, step }: { paper: PaperCase; step: number }) {
  const reading = step > 0 && step <= ROWS.length
  const found = step > paper.row
  const answered = step > ROWS.length
  return (
    <div>
      <Box sx={{ position: 'relative' }}>
        <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 2 }}>
          {paper.papers.map((p, i) => (
            <Box
              key={p.title}
              sx={{
                ...sheet,
                boxShadow: '0 10px 28px -10px rgba(4, 10, 24, 0.6)',
                // Loose papers straighten up as the reading starts.
                transform:
                  step === 0 ? `rotate(${TILT[i]}deg) translateY(${i % 2 ? 6 : 0}px)` : 'none',
                transition: `transform 600ms ${EASE}`,
                '@media (prefers-reduced-motion: reduce)': { transition: 'none' },
              }}
            >
              <Typography
                variant="body2"
                noWrap
                sx={{
                  height: HEAD,
                  lineHeight: `${HEAD}px`,
                  px: { xs: 2, sm: 3 },
                  fontWeight: 600,
                  fontSize: { xs: '0.75rem', sm: '0.875rem' },
                }}
              >
                {p.title}
              </Typography>
              {ROWS.map((name, row) => (
                <Figure
                  key={name}
                  name={name}
                  value={p.figures[row]}
                  read={step > row && row <= paper.row}
                  differs={found && row === paper.row && p.differs === true}
                />
              ))}
            </Box>
          ))}
        </Box>
        <Box
          aria-hidden="true"
          sx={{
            position: 'absolute',
            left: -8,
            right: -8,
            top: HEAD,
            height: ROW,
            borderRadius: 1.5,
            border: `2px solid ${primary.main}`,
            opacity: reading ? 1 : 0,
            transform: `translateY(${Math.min(Math.max(step - 1, 0), paper.row) * ROW}px)`,
            transition: `transform 420ms ${EASE}, opacity 240ms`,
          }}
        />
      </Box>
      <Box
        sx={{
          ...sheet,
          mt: 3,
          p: { xs: 4, sm: 5 },
          minHeight: { xs: 172, sm: 140 },
          opacity: answered ? 1 : 0,
          transform: answered ? 'none' : 'translateY(14px)',
          transition: answered
            ? `opacity 320ms, transform 520ms ${EASE}`
            : 'opacity 160ms, transform 160ms',
        }}
      >
        <StatusChip kind="danger" label={paper.finding} />
        <Typography sx={{ mt: 3 }}>“{paper.question}”</Typography>
        <Typography variant="body2" color={neutrals.textSecondary} sx={{ mt: 2 }}>
          Drafted for the buyer. It goes out only after the Owner approves it.
        </Typography>
      </Box>
    </div>
  )
}

interface FigureProps {
  name: string
  value: string | null
  read: boolean
  differs: boolean
}

function Figure({ name, value, read, differs }: FigureProps) {
  return (
    <Box
      sx={{
        height: ROW,
        px: { xs: 2, sm: 3 },
        borderTop: `1px solid ${neutrals.hairline}`,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: 1,
        color: differs ? chips.danger.text : undefined,
        // The figure that disagrees is marked from left to right, as with a pen.
        backgroundImage: `linear-gradient(${chips.danger.background}, ${chips.danger.background})`,
        backgroundRepeat: 'no-repeat',
        backgroundSize: differs ? '100% 100%' : '0% 100%',
        transition: `background-size ${differs ? 500 : 0}ms ${EASE}`,
      }}
    >
      <Box sx={{ minWidth: 0, lineHeight: 1.25 }}>
        <Box sx={{ fontSize: '0.75rem', color: differs ? 'inherit' : neutrals.textSecondary }}>
          {name}
        </Box>
        <Box sx={{ fontWeight: 600, fontSize: { xs: '0.8125rem', sm: '0.9375rem' } }}>
          {value ?? '—'}
        </Box>
      </Box>
      {value && (
        <Icon
          name={differs ? 'danger' : 'check'}
          weight={differs ? 'fill' : 'bold'}
          sx={{
            fontSize: 16,
            flexShrink: 0,
            display: { xs: 'none', sm: 'block' },
            color: differs ? 'inherit' : 'success.main',
            opacity: read ? 1 : 0,
            transform: read ? 'scale(1)' : 'scale(0.5)',
            transition: `opacity 160ms, transform 320ms ${EASE}`,
          }}
        />
      )}
    </Box>
  )
}
