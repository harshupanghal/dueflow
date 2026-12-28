import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import FormControlLabel from '@mui/material/FormControlLabel'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { ReactNode } from 'react'
import { SearchField } from './SearchField'

export interface Pick {
  id: string
  title: string
  detail?: ReactNode
  /** Why it cannot be chosen: it is here already, or something about it is not usable. */
  blocked?: string | null
  /** Worth a look before it is chosen. */
  warning?: string | null
}

interface Props {
  label: string
  items: Pick[]
  /** The account holds more than it listed. */
  more: boolean
  searchHint: string
  /** How many can be handled at once. */
  most: number
  busy: boolean
  testId: string
  action: (chosen: number) => string
  onChosen: (ids: string[]) => void
}

const SHOWN = 50

/** Records of an outside account: a person looks for them, ticks some and does one thing. */
export function PickList(props: Props) {
  const { items, most, busy, testId } = props
  const [search, setSearch] = useState('')
  const [chosen, setChosen] = useState<string[]>([])
  const words = search.trim().toLowerCase()
  const found = items.filter((i) => i.title.toLowerCase().includes(words))
  const full = chosen.length >= most

  const toggle = (id: string, on: boolean) =>
    setChosen((now) => (on ? [...now, id] : now.filter((x) => x !== id)))

  return (
    <section aria-label={props.label}>
      <SearchField
        hint={props.searchHint}
        value={search}
        onChange={setSearch}
        testId={`${testId}-search`}
      />
      <Box component="ul" sx={{ listStyle: 'none', m: 0, mt: 4, p: 0 }}>
        {found.slice(0, SHOWN).map((item) => {
          const on = chosen.includes(item.id)
          const said = item.blocked ?? item.warning
          return (
            <Box
              component="li"
              key={item.id}
              data-testid={`${testId}-item`}
              sx={{ py: 2, borderTop: 1, borderColor: 'divider' }}
            >
              <FormControlLabel
                control={
                  <Checkbox
                    checked={on}
                    disabled={busy || Boolean(item.blocked) || (full && !on)}
                    onChange={(e) => toggle(item.id, e.target.checked)}
                  />
                }
                label={item.title}
                slotProps={{ typography: { sx: { fontWeight: 500, overflowWrap: 'anywhere' } } }}
              />
              <Typography variant="body2" component="div" color="textSecondary" sx={{ pl: 8 }}>
                {item.detail}
                {said && (
                  <Box component="span" sx={{ display: 'block', color: 'warning.main' }}>
                    {said}
                  </Box>
                )}
              </Typography>
            </Box>
          )
        })}
      </Box>
      <Typography variant="body2" color="textSecondary" role="status" sx={{ py: 3 }}>
        {found.length === 0 && 'Nothing found.'}
        {found.length > SHOWN && `${SHOWN} of ${found.length} shown. Search to see the others. `}
        {props.more && 'Only the newest ones are listed. '}
        {full && `Up to ${most} at a time.`}
      </Typography>
      <Button
        variant="contained"
        size="small"
        disabled={busy || chosen.length === 0}
        data-testid={`${testId}-add`}
        onClick={() => props.onChosen(chosen)}
      >
        {busy ? 'One moment…' : props.action(chosen.length)}
      </Button>
    </section>
  )
}
