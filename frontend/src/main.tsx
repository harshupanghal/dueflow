import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import { SessionProvider } from './api/session'
import './routes/pages'

// A page left open over a new release asks for files that are gone: fetch the new release, once.
window.addEventListener('vite:preloadError', () => {
  if (sessionStorage.getItem('dueflow-reloaded')) return
  sessionStorage.setItem('dueflow-reloaded', 'yes')
  window.location.reload()
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <SessionProvider>
        <App />
      </SessionProvider>
    </BrowserRouter>
  </StrictMode>,
)
