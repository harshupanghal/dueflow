// The one MUI theme, built only from the tokens. Light only: there is no other palette or mode switch.
// IBM Plex Sans is bundled from the app's own origin: latin subset, weights 400, 500 and 600 only.
import '@fontsource/ibm-plex-sans/latin-400.css'
import '@fontsource/ibm-plex-sans/latin-500.css'
import '@fontsource/ibm-plex-sans/latin-600.css'
import { createTheme } from '@mui/material/styles'
import { components } from './components'
import {
  baseFontSize,
  breakpoints,
  fontFamily,
  fontWeights,
  neutrals,
  primary,
  roles,
  spacingUnit,
} from './tokens'

export const theme = createTheme({
  palette: {
    mode: 'light',
    primary,
    success: roles.success,
    warning: roles.warning,
    error: roles.danger,
    info: roles.info,
    background: { default: neutrals.background, paper: neutrals.paper },
    text: { primary: neutrals.textPrimary, secondary: neutrals.textSecondary },
    divider: neutrals.hairline,
  },
  typography: {
    fontFamily,
    fontSize: baseFontSize,
    htmlFontSize: baseFontSize,
    fontWeightLight: fontWeights.regular,
    fontWeightRegular: fontWeights.regular,
    fontWeightMedium: fontWeights.medium,
    fontWeightBold: fontWeights.semibold,
    // Fixed rem steps: a working tool is read at one distance.
    h4: { fontSize: '1.75rem', lineHeight: 1.2, letterSpacing: '-0.02em', fontWeight: 600 },
    h5: { fontSize: '1.5rem', lineHeight: 1.25, letterSpacing: '-0.015em', fontWeight: 600 },
    h6: { fontSize: '1.125rem', lineHeight: 1.35, letterSpacing: '-0.01em', fontWeight: 600 },
    subtitle1: { fontSize: '0.9375rem', fontWeight: 600 },
    subtitle2: { fontSize: '0.9375rem', fontWeight: 600 },
    body1: { fontSize: '0.9375rem', lineHeight: 1.55 },
    body2: { fontSize: '0.875rem', lineHeight: 1.5 },
    button: { fontSize: '0.875rem', fontWeight: 500 },
    caption: { fontSize: '0.8125rem' },
  },
  spacing: spacingUnit,
  breakpoints: { values: breakpoints },
  components,
})
