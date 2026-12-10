// The one MUI theme, built only from the tokens. Light only: there is no other palette or mode switch.
// IBM Plex Sans is bundled from the app's own origin: latin subset, weights 400, 500 and 600 only.
import '@fontsource/ibm-plex-sans/latin-400.css'
import '@fontsource/ibm-plex-sans/latin-500.css'
import '@fontsource/ibm-plex-sans/latin-600.css'
import { createTheme } from '@mui/material/styles'
import {
  baseFontSize,
  breakpoints,
  fontFamily,
  fontWeights,
  focusRing,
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
    divider: neutrals.border,
  },
  typography: {
    fontFamily,
    fontSize: baseFontSize,
    htmlFontSize: baseFontSize,
    fontWeightLight: fontWeights.regular,
    fontWeightRegular: fontWeights.regular,
    fontWeightMedium: fontWeights.medium,
    fontWeightBold: fontWeights.semibold,
  },
  spacing: spacingUnit,
  breakpoints: { values: breakpoints },
  components: {
    MuiButtonBase: {
      styleOverrides: {
        root: {
          '&.Mui-focusVisible': { outline: `2px solid ${focusRing}`, outlineOffset: 2 },
        },
      },
    },
  },
})
