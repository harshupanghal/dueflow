import Box from '@mui/material/Box'
import { useParams } from 'react-router-dom'
import { useConnections } from '../api/useConnections'
import { DataRegion } from '../components/DataRegion'
import { Figures } from '../components/Figures'
import { GstNumber } from '../components/GstNumber'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { TIMING_LABELS, TIMINGS } from '../features/procurement/timings'
import { VendorOrders } from '../features/procurement/VendorOrders'
import { VendorPrices } from '../features/procurement/VendorPrices'
import { useVendor } from '../features/procurement/useVendor'
import { BackLink } from '../components/BackLink'

export default function VendorPage() {
  const { vendorId = '' } = useParams()
  const { has } = useConnections()
  const { state, vendor, error, reload } = useVendor(vendorId)
  return (
    <>
      <BackLink to="/procurement?part=suppliers">All suppliers</BackLink>
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        {vendor && (
          <>
            <PageHeader
              title={vendor.name}
              description="What your own quotations, orders and deliveries show. It is not a rating."
            />
            <Box sx={{ mb: 8, mt: -4 }}>
              <GstNumber
                kind="vendor"
                companyId={vendorId}
                companyName={vendor.name}
                gst={vendor.gst}
                canCheck={has('gst-check')}
              />
            </Box>
            <Figures
              figures={TIMINGS.map((t) => ({
                label: TIMING_LABELS[t],
                value: vendor.deliveries[t],
                bad: (t === 'late' || t === 'overdue') && vendor.deliveries[t] > 0,
              }))}
            />
            <Box sx={{ mt: 12 }}>
              <Panel>
                <VendorOrders orders={vendor.orders} />
              </Panel>
              <Panel>
                <VendorPrices items={vendor.items} />
              </Panel>
            </Box>
          </>
        )}
      </DataRegion>
    </>
  )
}
