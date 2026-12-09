import { routeRegistry } from './routes/registry'

describe('runner readiness', () => {
  it('runs vitest and loads the route registry', () => {
    expect(Array.isArray(routeRegistry)).toBe(true)
  })
})
