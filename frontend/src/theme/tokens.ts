// Design tokens: one white sheet, cool slate neutrals, a cobalt accent, IBM Plex Sans, light only.
// Space and type separate things; lines are hairlines and boxes are the exception. Every colour pair a person reads is listed in `contrast.ts` and tested against WCAG 2.1.

export const neutrals = {
  /** The navigation rail and quiet fills. The page itself is `paper`. */
  background: '#F6F8FB',
  paper: '#FFFFFF',
  textPrimary: '#152033',
  textSecondary: '#46546C',
  border: '#75849C',
  /** Decorative rules only; anything a person must see to operate uses `border`. */
  hairline: '#E4E9F1',
  /** Hover and the current place in the navigation. */
  subtle: '#ECF1F8',
} as const

/** The sign-in side panel and the landing page's dark band: a deep navy. `line` and `glow` are for
 *  drawings only. */
export const ink = {
  background: '#0E1B33',
  hover: '#1D3157',
  text: '#FFFFFF',
  muted: '#B7C6E4',
  line: '#3A5690',
  glow: '#7FA6FF',
}

export const primary = { main: '#1D4ED8', contrastText: '#FFFFFF' } as const

export type Role = 'success' | 'warning' | 'danger' | 'info'

export const roles: Record<Role, { main: string; contrastText: string }> = {
  success: { main: '#1E6B34', contrastText: '#FFFFFF' },
  warning: { main: '#8A5A00', contrastText: '#FFFFFF' },
  danger: { main: '#B3261E', contrastText: '#FFFFFF' },
  info: { main: '#1F5FA8', contrastText: '#FFFFFF' },
}

export type ChipKind = Role | 'neutral'

export const chipKinds: readonly ChipKind[] = ['success', 'warning', 'danger', 'info', 'neutral']

/** Status chip colours: deep text and icon on a pale tint of the role. */
export const chips: Record<ChipKind, { background: string; text: string }> = {
  success: { background: '#E3F1E7', text: '#14532D' },
  warning: { background: '#FFF3D6', text: '#6B4500' },
  danger: { background: '#FCE4E2', text: '#8C1D18' },
  info: { background: '#E1ECF8', text: '#174A85' },
  neutral: { background: '#E9EDF1', text: '#33404D' },
}

/** Read by a screen reader, not shown. */
export const readOnlyByScreenReader = {
  position: 'absolute',
  width: '1px',
  height: '1px',
  overflow: 'hidden',
  clipPath: 'inset(50%)',
  whiteSpace: 'nowrap',
} as const

/** Bars that show how a figure divides. The words and figures stand beside them. */
export const series = {
  held: '#1D4ED8',
  coming: '#5B8BEA',
  short: '#C9382E',
  /** Beside `held` when two amounts stand side by side: money that came in. */
  received: '#C2610C',
  /** Older money is darker. */
  ages: ['#5B8BEA', '#3A66D0', '#23479F', '#122A63'],
} as const

export const focusRing = primary.main

export const fontFamily = [
  '"IBM Plex Sans"',
  'system-ui',
  '-apple-system',
  '"Segoe UI"',
  'Roboto',
  '"Helvetica Neue"',
  'Arial',
  'sans-serif',
].join(', ')

export const baseFontSize = 16

/** The only weights bundled from @fontsource/ibm-plex-sans (see theme.ts). */
export const fontWeights = { regular: 400, medium: 500, semibold: 600 } as const

/** Spacing unit in px; theme.spacing(1, 2, 3, 4, 6, 8) gives 4, 8, 12, 16, 24 and 32 px. */
export const spacingUnit = 4

export const breakpoints = { xs: 0, sm: 600, md: 1024, lg: 1280, xl: 1536 } as const
