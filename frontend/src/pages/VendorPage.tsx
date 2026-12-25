import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import { Link, useParams } from 'react-router-dom'
import { DataRegion } from '../components/DataRegion'
import { Icon } from '../components/Icon'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { VendorOrders } from '../features/procurement/VendorOrders'
import { VendorPrices } from '../features/procurement/VendorPrices'
import { useVendor } from '../features/procurement/useVendor'

export default function VendorPage() {
  const { vendorId = '' } = useParams()
  const { state, vendor, error, reload } = useVendor(vendorId)
  return (
    <>
      <Button
        component={Link}
        to="/procurement"
        size="small"
        startIcon={<Icon name="back" />}
        sx={{ ml: -2, mb: 2 }}
      >
        Procurement
      </Button>
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        {vendor && (
          <>
            <PageHeader
              title={vendor.name}
              description="What your own quotations, orders and deliveries show. It is not a rating."
            />
            <Stack spacing={4}>
              <Panel>
                <VendorOrders orders={vendor.orders} />
              </Panel>
              <Panel>
                <VendorPrices items={vendor.items} />
              </Panel>
            </Stack>
          </>
        )}
      </DataRegion>
    </>
  )
}
