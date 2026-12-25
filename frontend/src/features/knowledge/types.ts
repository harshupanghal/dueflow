import type { components } from '../../api/schema'

type Schemas = components['schemas']

export type Library = Schemas['LibraryView']
export type LibraryDocument = Schemas['LibraryDocument']
export type SearchAnswer = Schemas['SearchView']
export type PassageFound = Schemas['PassageFound']
export type ResolutionFound = Schemas['ResolutionFound']
export type QuotePart = Schemas['QuotePart']
