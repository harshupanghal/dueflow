// How every MUI part looks, in one place, so screens never restyle controls themselves.
import type { Components, Theme } from '@mui/material/styles'
import { focusRing, fontWeights, neutrals, primary } from './tokens'

const float = '0 12px 32px rgba(16, 38, 48, 0.18)'

export const components: Components<Theme> = {
  MuiCssBaseline: {
    styleOverrides: {
      '::selection': { background: '#CBDCFA', color: neutrals.textPrimary },
      html: { scrollbarColor: `${neutrals.border} transparent` },
      body: {
        background: neutrals.paper,
        fontVariantNumeric: 'tabular-nums',
        WebkitFontSmoothing: 'antialiased',
      },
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
      root: { textTransform: 'none', borderRadius: 8, minHeight: 38, paddingInline: 16 },
      sizeSmall: { minHeight: 32, paddingInline: 12 },
      sizeLarge: { minHeight: 44 },
      outlined: { background: neutrals.paper },
    },
  },
  MuiPaper: { styleOverrides: { outlined: { borderRadius: 12 } } },
  // A label sits above its control, so a filled form still says what each value is.
  MuiInputLabel: {
    defaultProps: { shrink: true },
    styleOverrides: {
      outlined: {
        position: 'static',
        transform: 'none',
        maxWidth: 'none',
        marginBottom: 6,
        color: neutrals.textPrimary,
        fontSize: '0.875rem',
        fontWeight: fontWeights.medium,
        lineHeight: 1.4,
        whiteSpace: 'normal',
      },
    },
  },
  MuiOutlinedInput: {
    defaultProps: { notched: false },
    styleOverrides: {
      root: {
        borderRadius: 8,
        background: neutrals.paper,
        '& .MuiOutlinedInput-input.MuiInputBase-inputSizeSmall': { paddingBlock: 7.5 },
        '& .MuiOutlinedInput-notchedOutline': {
          top: 0,
          borderColor: neutrals.border,
          '& legend': { display: 'none' },
        },
      },
    },
  },
  MuiFormControl: {
    styleOverrides: {
      root: { '&.MuiFormControl-marginDense': { marginTop: 12, marginBottom: 0 } },
    },
  },
  // Filters read as words, not as a row of boxes; the chosen one is tinted.
  MuiToggleButton: {
    styleOverrides: {
      root: {
        textTransform: 'none',
        padding: '5px 12px',
        color: neutrals.textSecondary,
        '&.MuiToggleButton-root': { border: 0, borderRadius: 8, marginLeft: 0 },
        '&.Mui-selected, &.Mui-selected:hover': {
          background: neutrals.subtle,
          color: primary.main,
        },
      },
    },
  },
  MuiFormHelperText: { styleOverrides: { root: { marginInline: 0, marginTop: 6 } } },
  MuiDrawer: { styleOverrides: { paper: { boxShadow: float, border: 0 } } },
  MuiDialog: { styleOverrides: { paper: { borderRadius: 14, boxShadow: float, minWidth: 320 } } },
  MuiDialogActions: { styleOverrides: { root: { padding: '8px 24px 20px' } } },
  MuiAlert: { styleOverrides: { root: { borderRadius: 10, alignItems: 'center' } } },
  MuiChip: { styleOverrides: { root: { borderRadius: 999 } } },
  MuiTabs: {
    styleOverrides: {
      root: { minHeight: 44 },
      scrollButtons: { '&.Mui-disabled': { display: 'none' } },
    },
  },
  MuiTab: {
    styleOverrides: {
      root: {
        textTransform: 'none',
        minHeight: 44,
        minWidth: 0,
        gap: 4,
        padding: '10px 0',
        marginRight: 28,
      },
    },
  },
  MuiTableCell: {
    styleOverrides: {
      root: { borderColor: neutrals.hairline, padding: '14px 12px', verticalAlign: 'top' },
      head: {
        color: neutrals.textSecondary,
        fontWeight: fontWeights.medium,
        fontSize: '0.8125rem',
        lineHeight: 1.4,
        paddingBlock: 8,
        verticalAlign: 'bottom',
      },
    },
  },
  // The first column starts on the page's own left edge; a hovered row reaches just past it.
  MuiTableContainer: { styleOverrides: { root: { width: 'auto', marginInline: -12 } } },
  MuiTableRow: {
    styleOverrides: { root: { '&.MuiTableRow-hover:hover': { background: neutrals.background } } },
  },
}
