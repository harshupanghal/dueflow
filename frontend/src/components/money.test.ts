import { describe, expect, it } from 'vitest'
import { money } from './money'

describe('money', () => {
  it.each([
    ['0.00', '0.00'],
    ['999.50', '999.50'],
    ['1000.00', '1,000.00'],
    ['59000.00', '59,000.00'],
    ['118000.00', '1,18,000.00'],
    ['1020700.00', '10,20,700.00'],
    ['1234567890.05', '1,23,45,67,890.05'],
    ['-118000', '-1,18,000'],
  ])('groups %s as %s', (amount, shown) => {
    expect(money(amount)).toBe(shown)
  })

  it('keeps every digit of an amount too large for a number', () => {
    expect(money('12345678901234567890.12').replace(/,/g, '')).toBe('12345678901234567890.12')
  })

  it('leaves anything that is not a plain amount as it is', () => {
    expect(money('not known')).toBe('not known')
    expect(money('')).toBe('')
  })
})
