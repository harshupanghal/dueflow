// Add-only registration point for routes (shared file; later Units append an entry).
// One URL per page; the shell renders whatever is registered here.
import type { ComponentType } from 'react'

export interface RouteEntry {
  path: string
  label: string
  /** Shown in the top navigation when the user is signed in. */
  nav?: boolean
  /** Shown on its own, without the navigation. */
  bare?: boolean
  /** Route needs a signed-in user. */
  protected: boolean
  component: ComponentType
}

export const routeRegistry: RouteEntry[] = []

export function registerRoute(entry: RouteEntry): void {
  if (routeRegistry.some((r) => r.path === entry.path)) {
    throw new Error(`route ${entry.path} is already registered`)
  }
  routeRegistry.push(entry)
}
