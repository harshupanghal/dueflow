import type { components } from '../../api/schema'

type Schemas = components['schemas']

export type Inbox = Schemas['InboxView']
export type Patterns = Schemas['PatternsView']
export type Customer = Schemas['CustomerView']
export type PriceMove = Schemas['PriceMove']
export type Margins = Schemas['MarginsView']
export type Repeat = Schemas['RepeatView']
