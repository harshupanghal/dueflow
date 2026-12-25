import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { Link } from 'react-router-dom'
import { ink } from '../../theme/tokens'
import { ProductPreview } from './ProductPreview'
import { ON_INK, PAGE } from './layout'

export function Hero() {
  return (
    <Box
      component="section"
      sx={{
        color: ink.text,
        mt: '-1px',
        // The lists hang over the end of the dark band.
        background: `linear-gradient(${ink.background} 0 calc(100% - 180px), transparent 0)`,
      }}
    >
      <Box sx={{ ...PAGE, pt: { xs: 14, md: 24 } }}>
        <Box
          sx={{
            display: 'grid',
            gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: 'minmax(0, 7fr) minmax(0, 4fr)' },
            columnGap: 16,
            rowGap: 8,
            alignItems: 'end',
          }}
        >
          <Typography
            variant="h4"
            component="h1"
            sx={{
              fontSize: { xs: '2.375rem', sm: '3rem', md: '4rem' },
              lineHeight: 1.05,
              letterSpacing: '-0.03em',
            }}
          >
            Know what is holding up your orders and your money.
          </Typography>
          <Box>
            <Typography sx={{ color: ink.muted, fontSize: '1.125rem' }}>
              DueFlow reads the paperwork a factory already has, shows where it disagrees, and says
              why something is stuck.
            </Typography>
            <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 3, mt: 6 }}>
              <Button component={Link} to="/signup" size="large" variant="contained" sx={ON_INK}>
                Create your workspace
              </Button>
              <Button
                component={Link}
                to="/login"
                size="large"
                sx={{ color: ink.text, display: { xs: 'none', sm: 'inline-flex' } }}
              >
                Sign in
              </Button>
            </Box>
          </Box>
        </Box>
        <Box sx={{ mt: { xs: 12, md: 20 } }}>
          <ProductPreview />
        </Box>
      </Box>
    </Box>
  )
}
