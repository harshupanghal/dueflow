import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import { Link, useParams } from 'react-router-dom'
import { DataRegion } from '../components/DataRegion'
import { Icon } from '../components/Icon'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { OrdersSection } from '../features/procurement/OrdersSection'
import { QuotationsSection } from '../features/procurement/QuotationsSection'
import { usePurchase } from '../features/procurement/usePurchase'

export default function PurchasePage() {
  const { purchaseId = '' } = useParams()
  const { state, purchase, error, reload, setPurchase } = usePurchase(purchaseId)
  return (
    <>
      <Button
        component={Link}
        to="/procurement"
        size="small"
        startIcon={<Icon name="back" />}
        sx={{ ml: -2, mb: 2 }}
      >
        All purchases
      </Button>
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        {purchase && (
          <>
            <PageHeader title={purchase.title} />
            <Stack spacing={4}>
              <Panel>
                <QuotationsSection purchase={purchase} onChanged={setPurchase} />
              </Panel>
              {purchase.quotations.length > 0 && (
                <Panel>
                  <OrdersSection purchase={purchase} onChanged={setPurchase} />
                </Panel>
              )}
            </Stack>
          </>
        )}
      </DataRegion>
    </>
  )
}
