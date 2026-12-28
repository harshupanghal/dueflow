// The one place the browser talks to the backend. It adds the CSRF header to every change, turns the
// error envelope into an `ApiError`, and maps statuses to plain messages. No business rules here.

let csrfToken: string | null = null
let onUnauthorized: (() => void) | null = null
// Advanced by the session each time a session starts or ends. A request remembers the value it
// started under, so a 401 that belongs to an earlier session cannot end the current one.
let sessionEpoch = 0

// Calls whose 401 means "not signed in yet", not "the session ended". Matched exactly by method and
// path; no caller can add to or bypass this list.
const UNAUTHORIZED_EXEMPT = new Set(['POST /v1/auth/login', 'POST /v1/auth/google', 'GET /v1/me'])

export function setCsrfToken(token: string | null): void {
  csrfToken = token
}

/** The single reaction to a 401 (the session registers its reset here). `null` removes it. */
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  onUnauthorized = handler
}

/** Marks the start of a new session: a 401 from a request started before this no longer fires the
 *  401 hook (it still rejects with its `ApiError`). */
export function beginSession(): void {
  sessionEpoch += 1
}

export class ApiError extends Error {
  status: number
  code: string
  details: Record<string, unknown>
  requestId: string | null

  constructor(
    status: number,
    code: string,
    message: string,
    details: Record<string, unknown> = {},
    requestId: string | null = null,
  ) {
    super(message)
    this.status = status
    this.code = code
    this.details = details
    this.requestId = requestId
  }
}

/** The plain message a person sees for a failed request. */
export function messageFor(
  status: number,
  serverMessage?: string,
  retryAfter?: string | null,
): string {
  if (status === 401) return 'Please sign in again.'
  if (status === 403) return 'You do not have permission to do that.'
  if (status === 404) return 'We could not find that. It may have been removed.'
  if (status === 409)
    return serverMessage || 'This changed since you loaded it. Reload and try again.'
  if (status === 413) return serverMessage || 'That is too large. A file can have up to 10 MB.'
  if (status === 422) return serverMessage || 'Some values are not valid. Check them and try again.'
  if (status === 429) {
    const minutes = Math.ceil(Number(retryAfter) / 60)
    return minutes > 1
      ? `That was done too often. Try again in ${minutes} minutes.`
      : 'Too many attempts. Wait a moment and try again.'
  }
  if (status >= 500) return 'Something went wrong on our side. Try again in a moment.'
  return serverMessage || 'The request could not be completed.'
}

// Sign-in, sign-up and their email links run before any session exists, so their refusals mean
// something other than "not signed in" or "no permission": say what actually happened.
function authMessage(
  status: number,
  path: string,
  envelope: Record<string, unknown> | undefined,
): string | undefined {
  if (!path.startsWith('/v1/auth/')) return undefined
  const reason = (envelope?.details as { reason?: unknown } | undefined)?.reason
  if (status === 403 && reason === 'csrf_invalid')
    return 'This address is not where DueFlow expects to be opened. Open DueFlow from its main address and try again.'
  const serverMessage = typeof envelope?.message === 'string' ? envelope.message : undefined
  if (
    (status === 401 || status === 403) &&
    (path === '/v1/auth/login' || path === '/v1/auth/google')
  )
    return serverMessage
  return undefined
}

export function errorText(error: unknown): string {
  if (error instanceof ApiError) return error.message
  return 'The request could not be completed. Check your connection and try again.'
}

interface Options {
  json?: unknown
  form?: FormData
  headers?: Record<string, string>
  /** The answer is a file, not JSON. */
  file?: boolean
}

export async function request<T>(method: string, path: string, options: Options = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json', ...options.headers }
  let body: BodyInit | undefined
  if (options.json !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(options.json)
  } else if (options.form) {
    body = options.form
  }
  if (method !== 'GET' && csrfToken) headers['X-CSRF-Token'] = csrfToken
  const startedIn = sessionEpoch

  let response: Response
  try {
    response = await fetch(path, { method, headers, body, credentials: 'same-origin' })
  } catch {
    throw new ApiError(0, 'network', 'We could not reach the server. Check your connection.')
  }
  if (response.status === 204) return undefined as T
  if (options.file && response.ok) return (await response.blob()) as T
  let payload: unknown = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }
  if (!response.ok) {
    const exempt = UNAUTHORIZED_EXEMPT.has(`${method} ${path}`)
    if (response.status === 401 && !exempt && startedIn === sessionEpoch) onUnauthorized?.()
    const envelope = (payload as { error?: Record<string, unknown> } | null)?.error
    const serverMessage = typeof envelope?.message === 'string' ? envelope.message : undefined
    throw new ApiError(
      response.status,
      typeof envelope?.code === 'string' ? envelope.code : 'error',
      authMessage(response.status, path, envelope) ??
        messageFor(response.status, serverMessage, response.headers.get('Retry-After')),
      (envelope?.details as Record<string, unknown> | undefined) ?? {},
      typeof envelope?.requestId === 'string' ? envelope.requestId : null,
    )
  }
  return payload as T
}

export const api = {
  get: <T>(path: string) => request<T>('GET', path),
  file: (path: string) => request<Blob>('GET', path, { file: true }),
  post: <T>(path: string, json?: unknown, headers?: Record<string, string>) =>
    request<T>('POST', path, { json, headers }),
  put: <T>(path: string, json: unknown) => request<T>('PUT', path, { json }),
  patch: <T>(path: string, json: unknown) => request<T>('PATCH', path, { json }),
  del: <T>(path: string, json?: unknown) => request<T>('DELETE', path, { json }),
  upload: <T>(path: string, form: FormData) => request<T>('POST', path, { form }),
}

/** The one call that goes elsewhere: a file its owner just chose in Google Drive, with the access
 *  Google gave for it. `exportAs` turns one of Google's own documents into a file. */
export async function driveFile(token: string, id: string, exportAs?: string): Promise<Blob> {
  const file = `https://www.googleapis.com/drive/v3/files/${encodeURIComponent(id)}`
  const query = exportAs ? `/export?mimeType=${encodeURIComponent(exportAs)}` : '?alt=media'
  const failed = new ApiError(0, 'drive', 'Google Drive did not hand over that file.')
  let response: Response
  try {
    response = await fetch(file + query, {
      headers: { Authorization: `Bearer ${token}` },
      credentials: 'omit',
    })
  } catch {
    throw failed
  }
  if (!response.ok) throw failed
  return response.blob()
}
