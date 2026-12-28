import type { components } from '../../api/schema'

export type AuditPageBody = components['schemas']['AuditPage']
export type AuditItem = components['schemas']['AuditItem']
export type Area = NonNullable<AuditItem['area']>
type Subject = NonNullable<AuditItem['subject']>

export const AREAS: Record<Area, string> = {
  cases: 'Cases',
  approvals: 'Approvals and sending',
  payments: 'Payments',
  orders: 'Orders',
  stock: 'Stock and capacity',
  procurement: 'Procurement',
  records: 'Records',
  knowledge: 'Knowledge',
  access: 'People and access',
}

// The page that shows a record; what has none is named without a link.
const PAGES: Record<string, (id: string) => string> = {
  case: (id) => `/cases/${id}`,
  sales_order: (id) => `/orders/${id}`,
  purchase: (id) => `/procurement/${id}`,
  vendor: (id) => `/procurement/vendors/${id}`,
  payment_statement: (id) => `/payments/${id}`,
  stock_list: () => '/stock?part=material',
  work_list: () => '/stock?part=capacity',
  required_record: () => '/records',
  company_document: () => '/knowledge',
  data_source: () => '/settings?part=sources',
  connection: () => '/settings?part=accounts',
  user: () => '/team',
  invite: () => '/team',
}

export function pageOf(subject: Subject): string | undefined {
  return PAGES[subject.kind]?.(subject.id)
}
