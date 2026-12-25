import type { components } from '../../api/schema'

type Schemas = components['schemas']

export type OrderList = Schemas['SalesOrderList']
export type OrderSummary = Schemas['SalesOrderSummary']
export type SalesOrder = Schemas['SalesOrderView']
export type Reason = Schemas['AttentionReason']
export type Milestone = Schemas['MilestoneView']
export type Dispatch = Schemas['DispatchView']
export type Material = Schemas['MaterialView']
export type TallyDraft = Schemas['TallyDraft']
export type TallyOrder = TallyDraft['orders'][number]
export type PlacedOrder = Schemas['PlacedOrderView']
export type PlacedOrderList = Schemas['PlacedOrderList']

/** What every section of an order page takes: the order, and what to do with a changed one. */
export interface SectionProps {
  order: SalesOrder
  onChanged: (order: SalesOrder) => void
}
