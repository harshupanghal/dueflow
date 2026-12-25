import SvgIcon from '@mui/material/SvgIcon'
import type { SvgIconProps } from '@mui/material/SvgIcon'

// One stroke family for the whole app: 24px grid, 1.8px round strokes.
const PATHS = {
  knowledge: 'M12 6c-2-1.5-5-2-8-2v14c3 0 6 .5 8 2 2-1.5 5-2 8-2V4c-3 0-6 .5-8 2zM12 6v14',
  overview: 'M4 20V10M10 20V4M16 20v-7M22 20H2',
  cases: 'M4 7h16v12H4zM9 7V5h6v2M4 12h16',
  approvals: 'M9 12l2 2 4-4M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6z',
  orders:
    'M3 7h11v9H3zM14 10h4l3 3v3h-7M7 19.5a1.5 1.5 0 100-3 1.5 1.5 0 000 3zM17 19.5a1.5 1.5 0 100-3 1.5 1.5 0 000 3z',
  stock: 'M12 3l8 4.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9',
  payments: 'M3 6h18v12H3zM3 10h18M7 14h4',
  procurement: 'M3 5h3l2.5 10H18l2-7H7M9.5 19.5h.01M17 19.5h.01',
  records: 'M3 6h6l2 2h10v11H3zM9 13.5l2 2 4-4',
  team: 'M9 11a3 3 0 100-6 3 3 0 000 6zM3.5 19a5.5 5.5 0 0111 0M16 6a3 3 0 010 5.5M17 14a5 5 0 013.5 5',
  audit: 'M7 4h10v16H7zM10 9h4M10 13h4M10 17h2',
  file: 'M7 3h7l4 4v14H7zM14 3v4h4',
  back: 'M15 5l-7 7 7 7',
  check: 'M5 12.5l4.5 4.5L19 7.5',
  next: 'M9 5l7 7-7 7',
  close: 'M6 6l12 12M18 6L6 18',
  menu: 'M4 7h16M4 12h16M4 17h16',
  plus: 'M12 5v14M5 12h14',
} as const

export type IconName = keyof typeof PATHS

export function Icon({ name, ...props }: { name: IconName } & SvgIconProps) {
  return (
    <SvgIcon aria-hidden={props.titleAccess ? undefined : 'true'} {...props}>
      <path
        d={PATHS[name]}
        fill="none"
        stroke="currentColor"
        strokeWidth={1.8}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </SvgIcon>
  )
}
