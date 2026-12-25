import type { components } from '../../api/schema'

type Schemas = components['schemas']

export type Signals = Schemas['SignalsView']
export type NeededItem = Schemas['NeededItem']
export type Centre = Schemas['WorkCentre']
export type ImportInfo = Schemas['ImportView']
export type SignalOrder = Schemas['SignalOrder']

export interface SignalsProps {
  signals: Signals
  onChanged: (signals: Signals) => void
}
