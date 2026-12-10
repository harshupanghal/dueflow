import { Navigate, Route, Routes } from 'react-router-dom'
import type { ReactNode } from 'react'
import { useSession } from './api/session'
import { AppShell } from './components/AppShell'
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
  return (
    <AppThemeProvider>
      <AppShell pages={routeRegistry.filter((r) => r.nav)}>{children}</AppShell>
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
