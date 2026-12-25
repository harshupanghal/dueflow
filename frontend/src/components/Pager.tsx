import Box from '@mui/material/Box'
import IconButton from '@mui/material/IconButton'
import Typography from '@mui/material/Typography'
import { useRef } from 'react'
import { Icon } from './Icon'

interface Props {
  first: number
  shownCount: number
  count: number
  page: number
  pages: number
  setPage: (page: number) => void
}

/** Where a person is in a long list, and the way to its other pages. */
export function Pager({ first, shownCount, count, page, pages, setPage }: Props) {
  const foot = useRef<HTMLDivElement>(null)
  if (pages < 2) return null
  function go(to: number) {
    setPage(to)
    // The next page is read from its first row, not from where the last one ended.
    foot.current?.parentElement?.scrollIntoView?.({ block: 'start' })
  }
  return (
    <Box
      ref={foot}
      component="nav"
      aria-label="Pages of the list"
      sx={{ display: 'flex', alignItems: 'center', justifyContent: 'flex-end', gap: 2, mt: 3 }}
    >
      <Typography variant="body2" color="textSecondary" data-testid="pager" aria-live="polite">
        {first + 1}–{first + shownCount} of {count}
      </Typography>
      <IconButton
        size="small"
        aria-label="Previous page"
        disabled={page === 0}
        onClick={() => go(page - 1)}
      >
        <Icon name="previous" sx={{ fontSize: 18 }} />
      </IconButton>
      <IconButton
        size="small"
        aria-label="Next page"
        data-testid="next-page"
        disabled={page === pages - 1}
        onClick={() => go(page + 1)}
      >
        <Icon name="next" sx={{ fontSize: 18 }} />
      </IconButton>
    </Box>
  )
}
