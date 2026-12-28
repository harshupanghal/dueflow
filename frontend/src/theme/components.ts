// How every MUI part looks, in one place, so screens never restyle controls themselves.
import type { Components, Theme } from '@mui/material/styles'
import { breakpoints, focusRing, fontWeights, neutrals, primary } from './tokens'

const phone = `@media (max-width: ${breakpoints.sm - 0.05}px)`
const wide = `@media (min-width: ${breakpoints.md}px)`

const float = '0 12px 32px rgba(16, 38, 48, 0.18)'

export const components: Components<Theme> = {
  MuiCssBaseline: {
    styleOverrides: {
      '::selection': { background: '#CBDCFA', color: neutrals.textPrimary },
      strong: { fontWeight: fontWeights.medium },
      html: {
        '@media (prefers-reduced-motion: no-preference)': { scrollBehavior: 'smooth' },
        scrollbarColor: `${neutrals.border} transparent`,
      },
      body: {
        background: neutrals.paper,
        fontVariantNumeric: 'tabular-nums',
        WebkitFontSmoothing: 'antialiased',
      },
      a: { color: primary.main, textUnderlineOffset: 3 },
      'h1, h2, h3': { textWrap: 'balance' },
      // The window of Google Drive opens over the side panel a file field sits in.
      '.picker-dialog-bg': { zIndex: '1390 !important' },
      '.picker-dialog': { zIndex: '1400 !important' },
      // A file is chosen with the button inside; the frame around it stays quiet.
      '.MuiOutlinedInput-root:has(input[type="file"]) fieldset': {
        borderColor: neutrals.hairline,
      },
      'input[type="file"].MuiInputBase-input': { height: 'auto', padding: '5px 6px' },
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
        '& input::placeholder': { color: neutrals.textSecondary, opacity: 1 },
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
  MuiChip: {
    styleOverrides: {
      root: { borderRadius: 6, height: 24, fontWeight: fontWeights.medium, fontSize: '0.8125rem' },
      icon: { color: 'inherit', fontSize: 15, marginLeft: 7, marginRight: -4 },
    },
  },
  MuiTabs: {
    styleOverrides: {
      root: { minHeight: 44 },
      // Both arrows wait at the end and keep their place. One that came and went would change the
      // width of the row, and the row then jumps back to the chosen tab while someone scrolls it.
      scrollButtons: { order: 1, width: 36, '&.Mui-disabled': { opacity: 0.3 } },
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
      root: {
        borderColor: neutrals.hairline,
        padding: '11px 12px',
        fontSize: '0.875rem',
        lineHeight: 1.45,
        verticalAlign: 'top',
      },
      head: {
        color: neutrals.textSecondary,
        fontWeight: fontWeights.medium,
        fontSize: '0.8125rem',
        lineHeight: 1.4,
        paddingBlock: 9,
        verticalAlign: 'bottom',
        background: neutrals.paper,
      },
    },
  },
  MuiTableSortLabel: {
    styleOverrides: { root: { '&:hover, &.Mui-active': { color: neutrals.textPrimary } } },
  },
  // The first column starts on the page's own left edge; a hovered row reaches just past it.
  MuiTableContainer: {
    styleOverrides: {
      root: {
        width: 'auto',
        marginInline: -12,
        '&.rows': {
          '& tbody tr': { position: 'relative' },
          '& tbody td': { verticalAlign: 'middle' },
          // The first cell's link covers the row; any other link stays reachable above it.
          '& td:not(:first-of-type) :is(a, button)': { position: 'relative', zIndex: 1 },
          [wide]: {
            overflow: 'visible',
            '& thead th': { position: 'sticky', top: 0, zIndex: 2 },
          },
          [phone]: {
            '& thead': {
              position: 'absolute',
              width: 1,
              height: 1,
              overflow: 'hidden',
              clipPath: 'inset(50%)',
            },
            '& table, & tbody': { display: 'block' },
            '& tbody tr': {
              display: 'grid',
              gridTemplateColumns: 'repeat(2, minmax(0, 1fr))',
              gap: '8px 16px',
              padding: '14px 12px',
              borderBottom: `1px solid ${neutrals.hairline}`,
            },
            '& tbody td': { display: 'block', border: 0, padding: 0, textAlign: 'left' },
            '& tbody td:first-of-type': { gridColumn: '1 / -1' },
            '& tbody td:empty, & tbody td.wide-only': { display: 'none' },
            '& tbody td[data-label]:not(:first-of-type)::before': {
              content: 'attr(data-label)',
              display: 'block',
              fontSize: '0.8125rem',
              color: neutrals.textSecondary,
            },
          },
        },
      },
    },
  },
  MuiTableRow: {
    styleOverrides: { root: { '&.MuiTableRow-hover:hover': { background: neutrals.background } } },
  },
  MuiSkeleton: { defaultProps: { animation: 'wave' } },
}
