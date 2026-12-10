/// <reference types="vite/client" />
import { describe, expect, it } from 'vitest'
import { contrastPairs, contrastRatio, requiredRatio } from './contrast'
import { theme } from './theme'
import { chipKinds, roles } from './tokens'

describe('contrastRatio', () => {
  it('matches known WCAG values', () => {
    expect(contrastRatio('#000000', '#FFFFFF')).toBeCloseTo(21, 5)
    expect(contrastRatio('#FFFFFF', '#000000')).toBeCloseTo(21, 5)
    expect(contrastRatio('#0B6E69', '#0B6E69')).toBe(1)
    // #767676 on white is the classic 4.54:1 grey.
    expect(contrastRatio('#767676', '#FFFFFF')).toBeCloseTo(4.54, 2)
  })

  it('accepts short hex and is case-insensitive', () => {
    expect(contrastRatio('#fff', '#000')).toBeCloseTo(21, 5)
    expect(contrastRatio('#abcdef', '#ABCDEF')).toBe(1)
  })

  it('rejects a colour that is not a hex value', () => {
    expect(() => contrastRatio('teal', '#FFFFFF')).toThrow()
    expect(() => contrastRatio('#12345', '#FFFFFF')).toThrow()
  })

  it('requires 4.5:1 for text and 3:1 for large text and interface parts', () => {
    expect(requiredRatio('text')).toBe(4.5)
    expect(requiredRatio('large')).toBe(3)
    expect(requiredRatio('ui')).toBe(3)
  })
})

describe('theme colour pairs', () => {
  it.each(contrastPairs.map((p) => [p.name, p] as const))('%s meets its minimum', (_, pair) => {
    expect(contrastRatio(pair.foreground, pair.background)).toBeGreaterThanOrEqual(
      requiredRatio(pair.kind),
    )
  })

  it('cover the primary action, every chip kind, the surfaces and body text', () => {
    const names = contrastPairs.map((p) => p.name)
    expect(names).toContain('primary contrast text on primary')
    expect(names).toContain('body text on page background')
    expect(names).toContain('body text on paper')
    expect(names).toContain('secondary text on page background')
    expect(names).toContain('focus ring on paper')
    for (const kind of chipKinds) expect(names).toContain(`${kind} chip text on chip background`)
    for (const role of ['success', 'warning', 'danger', 'info'])
      expect(names).toContain(`${role} contrast text on ${role}`)
  })
})

describe('theme', () => {
  it('is light only with the Ledger primary', () => {
    expect(theme.palette.mode).toBe('light')
    expect(theme.palette.primary.main).toBe('#0B6E69')
  })

  it('uses IBM Plex Sans first with a sans-serif fallback at 16 px', () => {
    const family = String(theme.typography.fontFamily)
    expect(family.startsWith('"IBM Plex Sans"')).toBe(true)
    expect(family).toMatch(/sans-serif$/)
    expect(theme.typography.fontSize).toBe(16)
    expect(theme.typography.htmlFontSize).toBe(16)
  })

  it('spaces on a 4 px unit covering 4, 8, 12, 16, 24 and 32 px', () => {
    expect(theme.spacing(1)).toBe('4px')
    expect([1, 2, 3, 4, 6, 8].map((n) => theme.spacing(n))).toEqual([
      '4px',
      '8px',
      '12px',
      '16px',
      '24px',
      '32px',
    ])
  })

  it('breaks at 600 and 1024 px', () => {
    expect(theme.breakpoints.values.sm).toBe(600)
    expect(theme.breakpoints.values.md).toBe(1024)
  })

  it('maps the status roles onto the palette, danger as error', () => {
    expect(theme.palette.error.main).toBe(roles.danger.main)
    expect(theme.palette.error.contrastText).toBe(roles.danger.contrastText)
    for (const role of ['success', 'warning', 'info'] as const) {
      expect(theme.palette[role].main).toBe(roles[role].main)
      expect(theme.palette[role].contrastText).toBe(roles[role].contrastText)
    }
  })
})

// The theme's own source files, as text (test files excluded).
const sources = import.meta.glob<string>(['./*.ts', './*.tsx', '!./*.test.*'], {
  query: '?raw',
  import: 'default',
  eager: true,
})

/** Every value under a key starting with `fontWeight`, at any depth. */
function fontWeightsIn(value: unknown, found: unknown[] = []): unknown[] {
  if (value && typeof value === 'object') {
    for (const [key, inner] of Object.entries(value)) {
      if (key.startsWith('fontWeight')) found.push(inner)
      else fontWeightsIn(inner, found)
    }
  }
  return found
}

describe('IBM Plex Sans', () => {
  const text = Object.values(sources).join('\n')
  // Every quoted module name under @fontsource, whatever the import form.
  const fontImports = [...text.matchAll(/['"](@fontsource\/[^'"]*)['"]/g)].map((m) => m[1])

  it('reads the theme sources', () => {
    expect(Object.keys(sources)).toEqual(expect.arrayContaining(['./theme.ts', './tokens.ts']))
    expect(Object.keys(sources).some((path) => path.includes('.test.'))).toBe(false)
  })

  it('imports only the latin 400, 500 and 600 entries, each once, and no other @fontsource', () => {
    expect(fontImports.sort()).toEqual([
      '@fontsource/ibm-plex-sans/latin-400.css',
      '@fontsource/ibm-plex-sans/latin-500.css',
      '@fontsource/ibm-plex-sans/latin-600.css',
    ])
    expect(fontImports).not.toContain('@fontsource/ibm-plex-sans')
  })

  it('loads nothing from another origin', () => {
    expect(text).not.toMatch(/https?:\/\//)
  })

  it('names IBM Plex Sans first and ends the stack with sans-serif', () => {
    const family = String(theme.typography.fontFamily)
    expect(family.startsWith('"IBM Plex Sans"')).toBe(true)
    expect(family.endsWith('sans-serif')).toBe(true)
  })

  it('uses only weights 400, 500 and 600', () => {
    const weights = fontWeightsIn({ typography: theme.typography, components: theme.components })
    expect(weights.length).toBeGreaterThan(10)
    // MUI's `inherit` variant takes the parent's weight rather than setting one.
    for (const weight of weights) expect([400, 500, 600, 'inherit']).toContain(weight)
  })
})
