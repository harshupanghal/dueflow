import { useParams } from 'react-router-dom'
import { DataRegion } from '../components/DataRegion'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { OrdersSection } from '../features/procurement/OrdersSection'
import { QuotationsSection } from '../features/procurement/QuotationsSection'
import { usePurchase } from '../features/procurement/usePurchase'
import { BackLink } from '../components/BackLink'

export default function PurchasePage() {
  const { purchaseId = '' } = useParams()
  const { state, purchase, error, reload, setPurchase } = usePurchase(purchaseId)
  return (
    <>
      <BackLink to="/procurement">All purchases</BackLink>
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        {purchase && (
          <>
            <PageHeader title={purchase.title} />
            <div>
              <Panel>
                <QuotationsSection purchase={purchase} onChanged={setPurchase} />
              </Panel>
              {purchase.quotations.length > 0 && (
                <Panel>
                  <OrdersSection purchase={purchase} onChanged={setPurchase} />
                </Panel>
              )}
            </div>
          </>
        )}
      </DataRegion>
    </>
  )
}
