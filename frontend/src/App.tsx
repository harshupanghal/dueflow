import AppBar from '@mui/material/AppBar'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Container from '@mui/material/Container'
import Toolbar from '@mui/material/Toolbar'
import Typography from '@mui/material/Typography'
import { Link, Navigate, Route, Routes } from 'react-router-dom'
import type { ReactNode } from 'react'
import { useSession } from './api/session'
import { AppThemeProvider } from './theme/AppThemeProvider'
import { routeRegistry } from './routes/registry'
import type { RouteEntry } from './routes/registry'

function Guard({ entry, children }: { entry: RouteEntry; children: ReactNode }) {
  const { me, loading } = useSession()
  if (!entry.protected) return <>{children}</>
  if (loading) return <p role="status">Loading…</p>
  if (!me) return <Navigate to="/login" replace />
  return <>{children}</>
}

function Shell({ children }: { children: ReactNode }) {
  const { me, signOut } = useSession()
  return (
    <AppThemeProvider>
      <AppBar position="static">
        <Toolbar sx={{ gap: 2 }}>
          <Typography variant="h6" component="strong">
            DueFlow
          </Typography>
          <Box component="nav" aria-label="Main" sx={{ display: 'flex', gap: 1, flexGrow: 1 }}>
            {me &&
              routeRegistry
                .filter((r) => r.nav)
                .map((r) => (
                  <Button
                    key={r.path}
                    color="inherit"
                    component={Link}
                    to={r.path}
                    data-testid={`nav-${r.label.toLowerCase()}`}
                  >
                    {r.label}
                  </Button>
                ))}
          </Box>
          {me && (
            <>
              <Typography variant="body2">
                {me.email} ({me.role})
              </Typography>
              <Button color="inherit" data-testid="sign-out" onClick={() => void signOut()}>
                Sign out
              </Button>
            </>
          )}
        </Toolbar>
      </AppBar>
      <Container component="main" maxWidth="md" sx={{ py: 3 }}>
        {children}
      </Container>
    </AppThemeProvider>
  )
}

export default function App() {
  return (
    <Shell>
      <Routes>
        {routeRegistry.map((entry) => (
          <Route
            key={entry.path}
            path={entry.path}
            element={
              <Guard entry={entry}>
                <entry.component />
              </Guard>
            }
          />
        ))}
        <Route path="*" element={<Navigate to="/cases" replace />} />
      </Routes>
    </Shell>
  )
}
