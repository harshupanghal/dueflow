import { vi } from 'vitest'

export function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

export function errorResponse(
  status: number,
  code: string,
  message: string,
  details?: Record<string, unknown>,
): Response {
  return jsonResponse({ error: { code, message, requestId: 'req-1', details } }, status)
}

export interface Call {
  method: string
  path: string
  init: RequestInit
}

type Handler = (call: Call) => Response | Promise<Response>

/** Replaces `fetch` with a router keyed by "METHOD /path" (query string ignored). Unknown routes
 *  answer 404 so a test never silently talks to a real server. */
export function mockApi(handlers: Record<string, Handler>) {
  const calls: Call[] = []
  const fn = vi.fn(async (path: string, init: RequestInit = {}) => {
    const method = init.method ?? 'GET'
    const call = { method, path, init }
    calls.push(call)
    const handler = handlers[`${method} ${path.split('?')[0]}`]
    if (!handler) return errorResponse(404, 'not_found', 'Not found')
    return handler(call)
  })
  vi.stubGlobal('fetch', fn)
  return { calls, fn }
}
