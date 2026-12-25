import Box from '@mui/material/Box'
import { Navigate, Route, Routes, matchPath, useLocation } from 'react-router-dom'
import { Suspense } from 'react'
import type { ReactNode } from 'react'
import { CHOOSE } from './api/firstPage'
import { useSession } from './api/session'
import { LogoMark } from './components/Brand'
import { AppShell } from './components/AppShell'
import { AppThemeProvider } from './theme/AppThemeProvider'
import { routeRegistry } from './routes/registry'
import type { RouteEntry } from './routes/registry'

function Guard({ entry, children }: { entry: RouteEntry; children: ReactNode }) {
  const { me, loading } = useSession()
  if (!entry.protected) return <>{children}</>
  if (loading) return <Opening />
  if (!me) return <Navigate to="/login" replace />
  if (me.erasedAt && entry.path !== CHOOSE) return <Navigate to={CHOOSE} replace />
  return <Suspense fallback={<Opening />}>{children}</Suspense>
}

/** While it is not yet known who is asking, or the app is still on its way. */
function Opening() {
  return (
    <Box
      role="status"
      aria-label="Loading"
      sx={{ display: 'grid', placeItems: 'center', minHeight: '100dvh' }}
    >
      <LogoMark sx={{ fontSize: 44, color: 'primary.main' }} />
    </Box>
  )
}

function Shell({ children }: { children: ReactNode }) {
  const { pathname } = useLocation()
  const bare = routeRegistry.some((r) => r.bare && matchPath(r.path, pathname))
  return (
    <AppThemeProvider>
      <AppShell bare={bare} pages={routeRegistry.filter((r) => r.nav)}>
        {children}
      </AppShell>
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
