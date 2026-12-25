import { useState } from 'react'
import { api, errorText } from '../../api/client'
import { csvFile } from '../../api/csvFile'
import type { Buyer } from '../../api/types'
import { useAction } from '../../api/useAction'
import { useResource } from '../../api/useResource'
import type { SalesOrder, TallyDraft, TallyOrder } from './types'

/** One order of the file: whether to add it, for whom, and what became of it. */
export interface Choice {
  order: TallyOrder
  chosen: boolean
  buyerId: string // blank: a new buyer with the name Tally has
  result: 'added' | string | null // or why it was refused
}

export const canAdd = ({ order, result }: Choice) =>
  !order.alreadyAdded && !order.problem && result !== 'added'

/** Reads a Tally export, then adds the chosen orders one by one, each like an order from a CSV. */
export function useTallyImport(onAdded: () => void) {
  const { busy, error, run } = useAction()
  const buyers = useResource(() => api.get<{ items: Buyer[] }>('/v1/buyers'), [])
  const [choices, setChoices] = useState<Choice[] | null>(null)
  const [fileName, setFileName] = useState('')

  const change = (at: number, over: Partial<Choice>) =>
    setChoices((now) => now && now.map((c, i) => (i === at ? { ...c, ...over } : c)))

  async function read(file: File | null) {
    setChoices(null)
    if (!file) return
    const form = new FormData()
    form.set('file', file)
    const draft = await run(() => api.upload<TallyDraft>('/v1/orders/tally-drafts', form))
    if (!draft) return
    setFileName(draft.fileName)
    setChoices(
      draft.orders.map((order) => {
        const choice = { order, chosen: false, buyerId: order.buyerId ?? '', result: null }
        return { ...choice, chosen: canAdd(choice) }
      }),
    )
  }

  async function addOne({ order }: Choice, buyerId: string) {
    const form = new FormData()
    form.set('buyerId', buyerId)
    form.set('reference', order.reference)
    form.set('orderedOn', order.orderedOn ?? '')
    form.set('dueOn', order.dueOn ?? '')
    const rows = order.lines.map((line) => [line.item, line.unit, line.quantity])
    form.set('file', csvFile(['item', 'unit', 'quantity'], rows, fileName))
    await api.upload<SalesOrder>('/v1/orders', form)
  }

  async function add() {
    const created = new Map<string, string>() // two orders of one new buyer make one buyer
    await run(async () => {
      for (const [at, choice] of (choices ?? []).entries()) {
        if (!choice.chosen || !canAdd(choice)) continue
        const { party } = choice.order
        try {
          let buyerId = choice.buyerId || created.get(party.toLowerCase())
          if (!buyerId) {
            buyerId = (await api.post<Buyer>('/v1/buyers', { name: party })).buyerId
            created.set(party.toLowerCase(), buyerId)
          }
          change(at, { buyerId })
          await addOne(choice, buyerId)
          change(at, { result: 'added', chosen: false })
        } catch (e) {
          change(at, { result: errorText(e) })
        }
      }
    })
    onAdded()
  }

  return { buyers: buyers.data?.items ?? [], choices, busy, error, read, change, add }
}
