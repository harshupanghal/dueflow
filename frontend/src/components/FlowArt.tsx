import Box from '@mui/material/Box'
import { ink } from '../theme/tokens'
import { LogoMark } from './Brand'

// Where each loose line starts, and which of the mark's two inlets it joins.
const LINES: [from: number, inlet: number][] = [
  [30, 178],
  [96, 178],
  [150, 178],
  [250, 222],
  [312, 222],
  [372, 222],
]
const path = (from: number, inlet: number) => `M0 ${from}C150 ${from} 150 ${inlet} 262 ${inlet}`
const OUT = 'M347 200H600'

const motion = {
  '@keyframes draw': { from: { strokeDashoffset: 1 }, to: { strokeDashoffset: 0 } },
  '@keyframes travel': { from: { strokeDashoffset: 0.1 }, to: { strokeDashoffset: -1.02 } },
  '& .line': {
    strokeDasharray: 1,
    animation: 'draw 1400ms cubic-bezier(0.16, 1, 0.3, 1) backwards',
  },
  // A pulse runs in along each line and leaves along the one that comes out, twice.
  '& .pulse': {
    strokeDasharray: '0.08 2',
    strokeDashoffset: 0.1,
    animation: 'travel 1600ms cubic-bezier(0.45, 0, 0.55, 1) 2',
  },
  '@media (prefers-reduced-motion: reduce)': {
    '& .line, & .pulse': { animation: 'none' },
    '& .pulse': { display: 'none' },
  },
} as const

/** Loose lines come together in the mark and leave as one: what the product does with paper. */
export function FlowArt() {
  return (
    <Box
      aria-hidden="true"
      sx={{ position: 'relative', aspectRatio: '600 / 400', width: '100%', ...motion }}
    >
      <svg viewBox="0 0 600 400" fill="none" width="100%" height="100%">
        {LINES.map(([from, inlet], i) => (
          <g key={from}>
            <Box
              component="path"
              className="line"
              pathLength={1}
              d={path(from, inlet)}
              stroke={ink.line}
              strokeWidth={2}
              sx={{ animationDelay: `${i * 70}ms` }}
            />
            <Box
              component="path"
              className="pulse"
              pathLength={1}
              d={path(from, inlet)}
              stroke={ink.glow}
              strokeWidth={3}
              strokeLinecap="round"
              sx={{ animationDelay: `${900 + i * 90}ms` }}
            />
          </g>
        ))}
        <Box
          component="path"
          className="line"
          pathLength={1}
          d={OUT}
          stroke={ink.glow}
          strokeWidth={4}
          sx={{ animationDelay: '900ms' }}
        />
      </svg>
      <LogoMark
        sx={{
          position: 'absolute',
          left: '50%',
          top: '50%',
          width: '24%',
          height: '36%',
          transform: 'translate(-50%, -50%)',
          color: ink.text,
        }}
      />
    </Box>
  )
}
