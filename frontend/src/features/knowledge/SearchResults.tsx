import Box from '@mui/material/Box'
import DownloadLink from '@mui/material/Link'
import Typography from '@mui/material/Typography'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Quote } from './Quote'
import type { PassageFound, ResolutionFound, SearchAnswer } from './types'
import { KINDS, OUTCOMES, searchedText } from './words'

/** The quoted sources, or plainly that there are none and which words were not found. */
export function SearchResults({ answer }: { answer: SearchAnswer }) {
  const { documents, resolutions, notFound, searched } = answer
  const nothing = documents.length + resolutions.length === 0
  return (
    <Box sx={{ mt: 4 }}>
      {nothing && (
        <Typography variant="subtitle1" data-testid="nothing-found" sx={{ mb: 1 }}>
          No approved document or past resolution covers this.
        </Typography>
      )}
      {notFound.length > 0 && (
        <Typography data-testid="words-not-found" sx={{ mb: 1 }}>
          Not found anywhere: {notFound.join(', ')}
        </Typography>
      )}
      <Typography variant="body2" color="textSecondary" data-testid="searched">
        {searchedText(searched)}
      </Typography>
      {documents.length > 0 && (
        <Group title="In company documents">
          {documents.map((d, i) => (
            <Passage key={`${d.documentId} ${i}`} found={d} />
          ))}
        </Group>
      )}
      {resolutions.length > 0 && (
        <Group title="In past resolutions">
          {resolutions.map((r, i) => (
            <Resolution key={`${r.caseId} ${i}`} found={r} />
          ))}
        </Group>
      )}
    </Box>
  )
}

function Group({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Box component="section" aria-label={title} sx={{ mt: 5 }}>
      <Typography variant="subtitle1" component="h3" sx={{ mb: 2 }}>
        {title}
      </Typography>
      <Box
        component="ul"
        sx={{ m: 0, p: 0, listStyle: 'none', display: 'grid', gap: 4, maxWidth: '75ch' }}
      >
        {children}
      </Box>
    </Box>
  )
}

function Passage({ found }: { found: PassageFound }) {
  return (
    <li data-testid="passage-found">
      <Typography>
        <Quote parts={found.quote} />
      </Typography>
      <Typography variant="body2" color="textSecondary" sx={{ mt: 1 }}>
        <DownloadLink href={`/v1/knowledge/documents/${found.documentId}/file`} download>
          {found.title}
        </DownloadLink>
        , {KINDS[found.kind].toLowerCase()}, page {found.page} of {found.pageCount}, approved{' '}
        {found.approvedOn}
      </Typography>
    </li>
  )
}

function Resolution({ found }: { found: ResolutionFound }) {
  return (
    <li data-testid="resolution-found">
      <Typography>
        <Quote parts={found.issue} />
      </Typography>
      <Typography>
        {OUTCOMES[found.outcome]}
        {found.note.length > 0 && ': '}
        <Quote parts={found.note} />
      </Typography>
      <Typography variant="body2" color="textSecondary" sx={{ mt: 1 }}>
        <Link to={`/cases/${found.caseId}`}>{found.caseNumber}</Link>, {found.buyerName}
        {found.invoiceNumber && `, invoice ${found.invoiceNumber}`}, resolved {found.resolvedOn}
      </Typography>
    </li>
  )
}
