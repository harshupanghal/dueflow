import Box from '@mui/material/Box'
import Tab from '@mui/material/Tab'
import Tabs from '@mui/material/Tabs'
import type { ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Icon } from './Icon'

export interface PageTab {
  id: string
  label: string
  /** The work of this part is finished: the tab carries a tick. */
  done?: boolean
  content: ReactNode
}

interface Props {
  label: string
  tabs: PageTab[]
  /** The tab shown when the address names none; the first one unless told otherwise. */
  initial?: string
}

/** The parts of a page, one at a time. The address remembers the part, so a link or Back returns
 *  to it. Hidden parts stay mounted: what is typed or running in them is kept. */
export function PageTabs({ label, tabs, initial = tabs[0].id }: Props) {
  const [params, setParams] = useSearchParams()
  const asked = params.get('part')
  const current = tabs.some((t) => t.id === asked) ? (asked as string) : initial
  return (
    <>
      <Tabs
        value={current}
        onChange={(_, id: string) => setParams({ part: id }, { replace: true })}
        variant="scrollable"
        allowScrollButtonsMobile
        aria-label={label}
        sx={{ borderBottom: 1, borderColor: 'divider', mb: 8 }}
      >
        {tabs.map((t) => (
          <Tab
            key={t.id}
            value={t.id}
            label={t.label}
            iconPosition="start"
            icon={
              t.done ? (
                <Icon
                  name="check"
                  titleAccess="Done"
                  sx={{ fontSize: 16, color: 'success.main' }}
                />
              ) : undefined
            }
            id={`tab-${t.id}`}
            aria-controls={`part-${t.id}`}
            data-testid={`tab-${t.id}`}
          />
        ))}
      </Tabs>
      {tabs.map((t) => (
        <Box
          key={t.id}
          role="tabpanel"
          id={`part-${t.id}`}
          aria-labelledby={`tab-${t.id}`}
          hidden={current !== t.id}
        >
          {t.content}
        </Box>
      ))}
    </>
  )
}
