import Link from '@mui/material/Link'

/** Downloads an original document. The backend checks access and records the view. */
export function DocumentLink({ documentId, label }: { documentId: string; label: string }) {
  return (
    <Link href={`/v1/documents/${documentId}`} download aria-label={label}>
      Download
    </Link>
  )
}
