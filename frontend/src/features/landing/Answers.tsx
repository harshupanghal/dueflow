import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { HEADING, PAGE } from './layout'
import { ProductPreview } from './ProductPreview'

export function Answers() {
  return (
    <Box
      component="section"
      id="answers"
      aria-labelledby="answers-heading"
      sx={{ bgcolor: 'background.default', py: { xs: 18, md: 26 }, scrollMarginTop: 56 }}
    >
      <Box sx={PAGE}>
        <Typography id="answers-heading" variant="h4" component="h2" sx={HEADING}>
          The four questions you ask every morning
        </Typography>
        <Typography color="textSecondary" sx={{ mt: 4, mb: 10, fontSize: '1.0625rem' }}>
          Pick one. This is how DueFlow answers it.
        </Typography>
        <ProductPreview />
      </Box>
    </Box>
  )
}
