import { count } from '../../components/count'
import type { ChipKind } from '../../theme/tokens'
import type { LibraryDocument, ResolutionFound, SearchAnswer } from './types'

export const KINDS: Record<LibraryDocument['kind'], string> = {
  policy: 'Policy',
  procedure: 'Procedure',
  other: 'Other document',
}

export const AUDIENCES: Record<LibraryDocument['audience'], string> = {
  everyone: 'Everyone in the company',
  owners: 'Owners only',
}

export const STATES: Record<LibraryDocument['state'], [ChipKind, string]> = {
  waiting: ['warning', 'Waiting for approval'],
  approved: ['success', 'Approved'],
  replaced: ['neutral', 'Replaced'],
}

export const OUTCOMES: Record<ResolutionFound['outcome'], string> = {
  'buyer-accepted': 'Buyer accepted',
  'invoice-corrected': 'Invoice corrected',
  'not-an-issue': 'Not an issue',
}

/** What the answer rests on, so an empty one is not read as "there is no such rule". */
export function searchedText({ documents, resolutions, unreadPages }: SearchAnswer['searched']) {
  const unread =
    unreadPages > 0
      ? ` ${count(unreadPages, 'page')} had no readable text and could be missed.`
      : ''
  return `Searched ${count(documents, 'approved document')} and ${count(resolutions, 'past resolution')}.${unread}`
}
