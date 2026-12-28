// Response shapes of the C1 contract that the screens read. The request bodies come from the
// generated `schema.ts`; FastAPI does not type these dict responses, so they are written here and
// kept honest by the backend contract test. No business rules live in this file.
import type { components } from './schema'

export type SignupBody = components['schemas']['SignupBody']
export type LoginBody = components['schemas']['LoginBody']
export type GoogleBody = components['schemas']['GoogleBody']
export type CasePayments = components['schemas']['CasePayments']
export type CaseAdjustment = components['schemas']['CaseAdjustment']
export type Receivables = components['schemas']['Receivables']
export type ReceivableItem = components['schemas']['ReceivableItem']
export type ApproveBody = components['schemas']['ApproveBody']

export type WorkspaceChoice = components['schemas']['WorkspaceChoice']
export type Invitation = components['schemas']['Invitation']
export type InvitePreview = components['schemas']['InvitePreview']

/** The person in the workspace being worked in, and the other workspaces of their address. */
export interface Me {
  userId: string
  email: string
  name?: string | null
  signInMethods?: string[]
  role: 'owner' | 'member' | string
  workspaceId: string
  workspaceName?: string
  workspaces?: WorkspaceChoice[]
  invitations?: Invitation[]
  /** The workspace is being deleted: nothing in it opens any more, and this is when it goes. */
  erasedAt?: string | null
  /** What this person may do with the workspace itself. */
  allowedActions?: string[]
  aiProcessingEnabled: boolean
  csrfToken?: string | null
}

export type CaseState =
  | 'new'
  | 'documents-ready'
  | 'values-review'
  | 'ready-for-checks'
  | 'checks-complete'
  | 'awaiting-approval'
  | 'sent'
  | string

export interface DocumentItem {
  documentId: string
  name: string
  documentType: 'po' | 'invoice' | string
  pageCount: number
  sizeBytes: number
}

export interface TimelineItem {
  eventId: string
  time: string
  kind: string
  summary?: string
}

export interface CaseSummary {
  caseId: string
  caseNumber: string
  buyerId: string
  poReference: string
  invoiceNumber?: string
  state: CaseState
  contentVersion: number
  allowedActions: string[]
  version?: number
  acceptanceRequested?: boolean
  closedAt?: string | null
  deleteOn?: string | null
  documents?: DocumentItem[]
  timeline?: TimelineItem[]
}

export interface Contact {
  contactId: string
  name: string
  email: string
}

export interface Buyer {
  buyerId: string
  name: string
  contacts?: Contact[]
  gst?: components['schemas']['GstNumberView']['gst']
}

export interface Source {
  documentId: string
  page: number
  quotedText: string
}

export type ValueStatus = 'unconfirmed' | 'confirmed' | 'corrected' | 'entered' | 'unresolved'

export interface ValueItem {
  fieldKey: string
  proposedValue: string | null
  currentValue: string | null
  status: ValueStatus | string
  moneyAffecting: boolean
  confidence: number | null
  valueVersion: number
  source?: Source
}

export interface Job {
  jobId: string
  status: 'queued' | 'running' | 'succeeded' | 'failed' | string
  failureReason: string | null
}

export interface CheckResult {
  ruleId: string
  lineRef: string | null
  outcome: 'pass' | 'fail' | string
  comparedValues: Record<string, string>
}

export interface CheckRun {
  checkRunId: string
  stale: boolean
  results: CheckResult[]
}

export interface Statement {
  text: string
  sources: Source[]
}

export interface CaseException {
  exceptionId: string
  issue?: string
  nextStep?: string
  unknowns?: string[]
  statements: Statement[]
  likelyOwner?: string
  category?: string
  severity?: 'high' | 'medium' | 'low'
  uncertainty?: 'confirmed' | 'incomplete-evidence' | 'cannot-determine'
  status?: 'open' | 'addressed' | 'resolved'
  resolutionOutcome?: string
  resolvedBy?: string
  resolvedAt?: string
  resolutionNote?: string
}

export interface Draft {
  draftId: string
  subject: string
  body: string
  draftVersion: number
  status: string
  proposedContactId?: string
  attachmentDocumentIds?: string[]
}

export interface Approval {
  approvalId: string
  status: string
  sendResult?: string | null
}

export interface ApprovalWarning {
  code: string
  effect: string
  requiresAddressCheck?: boolean
}

export interface ApprovalPreview extends Approval {
  subject: string
  body: string
  contentHash: string
  caseContentVersion: number
  selectedContactId: string | null
  candidateContacts: Contact[]
  attachments?: { documentId: string; name: string; sizeBytes: number }[]
  warnings: ApprovalWarning[]
}
