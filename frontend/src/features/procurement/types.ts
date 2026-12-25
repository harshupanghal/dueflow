import type { components } from '../../api/schema'

type Schemas = components['schemas']

export type Purchase = Schemas['PurchaseView']
export type PurchaseList = Schemas['PurchaseList']
export type PurchaseSummary = Schemas['PurchaseSummary']
export type VendorList = Schemas['VendorList']
export type Quotation = Schemas['QuotationView']
export type ComparedItem = Schemas['ComparedItem']
export type QuotedPrice = Schemas['QuotedPrice']
export type Order = Schemas['OrderView']
export type LineDraft = Schemas['LineDraft']
export type Delivery = Schemas['DeliveryView']
export type Vendor = Schemas['VendorItem']
export type VendorDetail = Schemas['VendorView']
export type OrderFinding = Schemas['OrderFinding']

export const ISSUE_LABELS: Record<ComparedItem['issues'][number], string> = {
  'not-quoted-by-all': 'Not quoted by all',
  'unit-differs': 'Units differ',
  'quantity-differs': 'Quantities differ',
}

export const FINDING_LABELS: Record<OrderFinding['kind'], string> = {
  'quote-expired': 'Ordered after the quotation expired',
  'unit-differs': 'Unit differs, so the price is not compared',
  'price-higher': 'Unit price higher than quoted',
  'price-lower': 'Unit price lower than quoted',
  'quantity-differs': 'Quantity differs',
  'tax-differs': 'Tax rate differs',
  'not-quoted': 'Ordered but not quoted',
  'not-ordered': 'Quoted but not ordered',
}

export const PRICED_LINES_HINT =
  'A PDF or scan is read for you to check. In a CSV the first row names the columns: item, quantity and unit price; description, unit and GST are read when present.'
