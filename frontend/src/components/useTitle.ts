import { useEffect } from 'react'

const PRODUCT = 'DueFlow: know what is holding up your orders and your money'

/** Names the browser tab after the page, or after the product where the page has no name. */
export function useTitle(title: string | null) {
  useEffect(() => {
    document.title = title ? `${title} | DueFlow` : PRODUCT
  }, [title])
}
