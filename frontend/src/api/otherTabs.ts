// One browser holds one session, so signing in or changing workspace in one tab changes it for all.
// The other tabs are told, and start again in the workspace now open instead of mixing two.

const channel =
  typeof BroadcastChannel === 'function' ? new BroadcastChannel('dueflow-session') : null

export function tellOtherTabs(workspaceId: string) {
  channel?.postMessage(workspaceId)
}

/** Calls `onChange` with the workspace another tab has just entered. */
export function hearOtherTabs(onChange: (workspaceId: string) => void): () => void {
  if (!channel) return () => undefined
  const hear = (event: MessageEvent) => onChange(String(event.data))
  channel.addEventListener('message', hear)
  return () => channel.removeEventListener('message', hear)
}
