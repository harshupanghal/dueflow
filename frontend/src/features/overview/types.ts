import type { components } from '../../api/schema'

type Schemas = components['schemas']

export type Inbox = Schemas['InboxView']
export type Patterns = Schemas['PatternsView']
export type Customer = Schemas['CustomerView']
export type PriceMove = Schemas['PriceMove']
export type Margins = Schemas['MarginsView']
export type PeriodName = Schemas['PeriodView']['name']
export type Trends = Schemas['TrendsView']
export type Month = Schemas['MonthView']
export type Repeat = Schemas['RepeatView']
