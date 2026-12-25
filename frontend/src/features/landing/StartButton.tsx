import Button from '@mui/material/Button'
import { Link } from 'react-router-dom'
import { Icon } from '../../components/Icon'
import { ON_INK } from './layout'

/** The page asks for one thing, always in the same words. */
export function StartButton() {
  return (
    <Button
      component={Link}
      to="/signup"
      size="large"
      variant="contained"
      endIcon={<Icon name="forward" />}
      sx={ON_INK}
    >
      Create your workspace
    </Button>
  )
}
