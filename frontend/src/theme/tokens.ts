// Design tokens for the Ledger direction: cool slate neutrals, a teal accent, IBM Plex Sans, light
// only. Every colour pair a person reads is listed in `contrast.ts` and tested against WCAG 2.1.

export const neutrals = {
  background: '#F4F6F8',
  paper: '#FFFFFF',
  textPrimary: '#1E2933',
  textSecondary: '#4A5866',
  border: '#7A8794',
  /** Decorative rules and card edges only; anything a person must see to operate uses `border`. */
  hairline: '#DFE5EA',
  /** Table heads, hover and quiet fills. */
  subtle: '#EEF2F4',
} as const

/** The navigation rail and the sign-in side panel: a deep shade of the teal. */
export const ink = { background: '#0C2F30', hover: '#16494A', text: '#FFFFFF', muted: '#B7D0CF' }

export const primary = { main: '#0B6E69', contrastText: '#FFFFFF' } as const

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
