import { Link, Navigate, Route, Routes } from 'react-router-dom'
import type { ReactNode } from 'react'
import { useSession } from './api/session'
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
    <div>
      <header style={{ display: 'flex', gap: 16, padding: 12, borderBottom: '1px solid #ccc' }}>
        <strong>DueFlow</strong>
        <nav aria-label="Main" style={{ display: 'flex', gap: 12 }}>
          {me &&
            routeRegistry
              .filter((r) => r.nav)
              .map((r) => (
                <Link key={r.path} to={r.path} data-testid={`nav-${r.label.toLowerCase()}`}>
                  {r.label}
                </Link>
              ))}
        </nav>
        {me && (
          <span style={{ marginLeft: 'auto' }}>
            {me.email} ({me.role}){' '}
            <button type="button" data-testid="sign-out" onClick={() => void signOut()}>
              Sign out
            </button>
          </span>
        )}
      </header>
      <main style={{ padding: 16, maxWidth: 960 }}>{children}</main>
    </div>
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
