import { PageHeader } from '../components/PageHeader'
import { PageTabs } from '../components/PageTabs'
import { AskPanel } from '../features/ask/AskPanel'
import { CustomersPanel } from '../features/overview/CustomersPanel'
import { InboxPanel } from '../features/overview/InboxPanel'
import { MarginPanel } from '../features/overview/MarginPanel'
import { PatternsRegion } from '../features/overview/PatternsRegion'
import { RepeatsPanel } from '../features/overview/RepeatsPanel'
import { TrendsPanel } from '../features/overview/TrendsPanel'
import { usePatterns } from '../features/overview/usePatterns'

export default function OverviewPage() {
  const patterns = usePatterns()
  return (
    <>
      <PageHeader title="Overview" description="What waits for you, and what your records show." />
      <PageTabs
        label="Overview"
        tabs={[
          { id: 'inbox', label: 'Needs attention', content: <InboxPanel /> },
          {
            id: 'customers',
            label: 'Customers and cash',
            content: (
              <PatternsRegion patterns={patterns}>
                {(p) => <CustomersPanel patterns={p} />}
              </PatternsRegion>
            ),
          },
          { id: 'ask', label: 'Ask a question', content: <AskPanel /> },
          { id: 'months', label: 'Month by month', content: <TrendsPanel /> },
          {
            id: 'costs',
            label: 'Costs and margin',
            content: (
              <PatternsRegion patterns={patterns}>
                {(p) => <MarginPanel patterns={p} />}
              </PatternsRegion>
            ),
          },
          {
            id: 'repeats',
            label: 'What keeps happening',
            content: (
              <PatternsRegion patterns={patterns}>
                {(p) => <RepeatsPanel repeats={p.repeats} />}
              </PatternsRegion>
            ),
          },
        ]}
      />
    </>
  )
}
