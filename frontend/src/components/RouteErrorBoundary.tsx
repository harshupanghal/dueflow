import Box from '@mui/material/Box'
import Link from '@mui/material/Link'
import Typography from '@mui/material/Typography'
import { Component } from 'react'
import type { ReactNode } from 'react'
import { Link as RouterLink } from 'react-router-dom'

interface Props {
  children: ReactNode
}

interface State {
  failed: boolean
}

/** Catches a render error in a route and shows a fixed message with a way back. It never shows or
 *  logs the error itself (NFR3.9, NFR3.11). */
export class RouteErrorBoundary extends Component<Props, State> {
  state: State = { failed: false }

  static getDerivedStateFromError(): State {
    return { failed: true }
  }

  render() {
    if (!this.state.failed) return this.props.children
    return (
      <Box role="alert" sx={{ p: 4 }}>
        <Typography component="h1" variant="h5" gutterBottom>
          Something went wrong
        </Typography>
        <Link component={RouterLink} to="/cases">
          Go to cases
        </Link>
      </Box>
    )
  }
}
