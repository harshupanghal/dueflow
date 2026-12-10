// How every MUI part looks, in one place, so screens never restyle controls themselves.
import type { Components, Theme } from '@mui/material/styles'
import { focusRing, fontWeights, neutrals, primary } from './tokens'

const lift = '0 1px 2px rgba(16, 38, 48, 0.06), 0 2px 8px rgba(16, 38, 48, 0.04)'
const float = '0 12px 32px rgba(16, 38, 48, 0.18)'

export const components: Components<Theme> = {
  MuiCssBaseline: {
    styleOverrides: {
      '::selection': { background: '#CBDCFA', color: neutrals.textPrimary },
      html: { scrollbarColor: `${neutrals.border} transparent` },
      body: { fontVariantNumeric: 'tabular-nums', WebkitFontSmoothing: 'antialiased' },
      a: { color: primary.main, textUnderlineOffset: 3 },
      'h1, h2, h3': { textWrap: 'balance' },
      'input[type="file"]::file-selector-button': {
        font: 'inherit',
        fontWeight: fontWeights.medium,
        marginRight: 12,
        padding: '3px 10px',
        borderRadius: 6,
        border: `1px solid ${neutrals.hairline}`,
        background: neutrals.subtle,
        color: neutrals.textPrimary,
        cursor: 'pointer',
      },
    },
  },
  MuiButtonBase: {
    styleOverrides: {
      root: {
        '&.Mui-focusVisible': { outline: `2px solid ${focusRing}`, outlineOffset: 2 },
      },
    },
  },
  MuiButton: {
    defaultProps: { disableElevation: true },
    styleOverrides: {
      root: { textTransform: 'none', borderRadius: 8, minHeight: 36, paddingInline: 16 },
      sizeSmall: { minHeight: 32, paddingInline: 12 },
      sizeLarge: { minHeight: 44 },
      outlined: { background: neutrals.paper },
    },
  },
  MuiPaper: { styleOverrides: { outlined: { borderRadius: 12 } } },
  MuiCard: { styleOverrides: { root: { boxShadow: lift } } },
  MuiOutlinedInput: {
    styleOverrides: {
      root: {
        borderRadius: 8,
        background: neutrals.paper,
        '& .MuiOutlinedInput-notchedOutline': { borderColor: neutrals.border },
      },
    },
  },
  MuiDialog: { styleOverrides: { paper: { borderRadius: 14, boxShadow: float, minWidth: 320 } } },
  MuiDialogActions: { styleOverrides: { root: { padding: '8px 24px 20px' } } },
  MuiAlert: { styleOverrides: { root: { borderRadius: 10, alignItems: 'center' } } },
  MuiChip: { styleOverrides: { root: { borderRadius: 999 } } },
  MuiTabs: { styleOverrides: { indicator: { height: 3, borderRadius: 3 } } },
  MuiTab: {
    styleOverrides: { root: { textTransform: 'none', minHeight: 48, minWidth: 0 } },
  },
  MuiTableCell: {
    styleOverrides: {
      root: { borderColor: neutrals.hairline },
      head: {
        background: neutrals.subtle,
        color: neutrals.textSecondary,
        fontWeight: fontWeights.semibold,
        fontSize: '0.8125rem',
      },
    },
  },
}
