import type { components } from '../../api/schema'

type Schemas = components['schemas']

export type RecordList = Schemas['RecordsView']
export type RequiredRecord = Schemas['RecordView']
export type RecordCopy = Schemas['CopyView']
export type CaseChecks = Schemas['CasesView']
export type CaseReadiness = Schemas['CaseReadiness']
export type DocumentType = CaseChecks['requiredDocuments'][number]
