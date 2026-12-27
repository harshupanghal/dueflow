import type { components } from '../../api/schema'

type Schemas = components['schemas']

export type AskReply = Schemas['AskView']
export type Answer = Schemas['Answer']
export type AnswerRow = Schemas['AnswerRow']
export type Examples = Schemas['ExamplesView']
