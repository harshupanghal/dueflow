import { describe, expect, it } from 'vitest'
import { useCan } from './useCan'

describe('useCan', () => {
  const allowed = ['approve', 'confirm-value']

  it('is true for an exact member of allowedActions', () => {
    expect(useCan(allowed, 'approve')).toBe(true)
    expect(useCan(allowed, 'confirm-value')).toBe(true)
  })

  it('is false for a name that is not in the list', () => {
    expect(useCan(allowed, 'send')).toBe(false)
  })

  it('is case-sensitive', () => {
    expect(useCan(allowed, 'Approve')).toBe(false)
    expect(useCan(['APPROVE'], 'approve')).toBe(false)
  })

  it('does not match a prefix or substring of a member', () => {
    expect(useCan(allowed, 'approv')).toBe(false)
    expect(useCan(allowed, 'confirm')).toBe(false)
    expect(useCan(allowed, 'value')).toBe(false)
    expect(useCan(['approve-all'], 'approve')).toBe(false)
  })

  it('is false for an empty list, undefined and null', () => {
    expect(useCan([], 'approve')).toBe(false)
    expect(useCan(undefined, 'approve')).toBe(false)
    expect(useCan(null, 'approve')).toBe(false)
  })
})
