// WCAG 2.1 contrast (NFR11.3): the ratio function and every theme colour pair that must meet it.
import { chipKinds, chips, focusRing, ink, neutrals, primary, roles } from './tokens'
import type { Role } from './tokens'

/** `text` needs 4.5:1; `large` text and `ui` parts (borders, focus, icons) need 3:1. */
export type PairKind = 'text' | 'large' | 'ui'

export interface ContrastPair {
  name: string
  foreground: string
  background: string
  kind: PairKind
}

export function requiredRatio(kind: PairKind): number {
  return kind === 'text' ? 4.5 : 3
}

function channels(hex: string): [number, number, number] {
  const match = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(hex)
  if (!match) throw new Error(`Not a hex colour: ${hex}`)
  const digits = match[1].length === 3 ? [...match[1]].map((d) => d + d).join('') : match[1]
  return [0, 2, 4].map((i) => parseInt(digits.slice(i, i + 2), 16) / 255) as [
    number,
    number,
    number,
  ]
}

function luminance(hex: string): number {
  const [r, g, b] = channels(hex).map((c) =>
    c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4,
  )
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

/** Contrast ratio between two hex colours, from 1 (same) to 21 (black on white). */
export function contrastRatio(foreground: string, background: string): number {
  const a = luminance(foreground)
  const b = luminance(background)
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)
}

const surfaces = [
  ['page background', neutrals.background],
  ['paper', neutrals.paper],
] as const

const roleNames: readonly Role[] = ['success', 'warning', 'danger', 'info']

export const contrastPairs: readonly ContrastPair[] = [
  ...surfaces.flatMap(([surface, background]): ContrastPair[] => [
    { name: `body text on ${surface}`, foreground: neutrals.textPrimary, background, kind: 'text' },
    {
      name: `secondary text on ${surface}`,
      foreground: neutrals.textSecondary,
      background,
      kind: 'text',
    },
    { name: `primary text on ${surface}`, foreground: primary.main, background, kind: 'text' },
    { name: `border on ${surface}`, foreground: neutrals.border, background, kind: 'ui' },
    { name: `focus ring on ${surface}`, foreground: focusRing, background, kind: 'ui' },
    ...roleNames.map((role): ContrastPair => ({
      name: `${role} text on ${surface}`,
      foreground: roles[role].main,
      background,
      kind: 'text',
    })),
  ]),
  ...(['textPrimary', 'textSecondary'] as const).map((tone): ContrastPair => ({
    name: `${tone} on a hovered or current navigation link`,
    foreground: neutrals[tone],
    background: neutrals.subtle,
    kind: 'text',
  })),
  {
    name: 'primary text on a hovered or current navigation link',
    foreground: primary.main,
    background: neutrals.subtle,
    kind: 'text',
  },
  ...[ink.background, ink.hover].flatMap((background): ContrastPair[] => [
    { name: `navigation text on ${background}`, foreground: ink.text, background, kind: 'text' },
    { name: `navigation detail on ${background}`, foreground: ink.muted, background, kind: 'text' },
  ]),
  {
    name: 'primary contrast text on primary',
    foreground: primary.contrastText,
    background: primary.main,
    kind: 'text',
  },
  ...roleNames.map((role): ContrastPair => ({
    name: `${role} contrast text on ${role}`,
    foreground: roles[role].contrastText,
    background: roles[role].main,
    kind: 'text',
  })),
  ...chipKinds.map((kind): ContrastPair => ({
    name: `${kind} chip text on chip background`,
    foreground: chips[kind].text,
    background: chips[kind].background,
    kind: 'text',
  })),
]
