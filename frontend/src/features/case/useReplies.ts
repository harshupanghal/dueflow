import { useCallback, useEffect, useState } from 'react'
import { api } from '../../api/client'

export interface Reply {
  replyId: string
  text: string
  classification: string | null
  classificationStatus: 'none' | 'proposed' | 'confirmed' | 'unavailable'
  receivedAt: string
}

interface Job {
  jobId: string
  status: string
}

const WAITING = ['queued', 'running']

/** The case's buyer replies. While the AI suggestion job runs, `suggesting` is true. */
export function useReplies(caseId: string, onChanged: () => void) {
  const [replies, setReplies] = useState<Reply[]>([])
  const [job, setJob] = useState<Job | null>(null)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    const data = await api.get<{ items: Reply[] }>(`/v1/cases/${caseId}/replies`)
    setReplies(data.items)
  }, [caseId])

  const report = useCallback((e: unknown) => setError((e as Error).message), [])

  useEffect(() => {
    load().catch(report)
  }, [load, report])

  useEffect(() => {
    if (!job || !WAITING.includes(job.status)) return
    const timer = setTimeout(() => {
      api
        .get<Job>(`/v1/jobs/${job.jobId}`)
        .then(async (next) => {
          if (!WAITING.includes(next.status)) await load()
          setJob(next)
        })
        .catch((e) => {
          setJob(null)
          report(e)
        })
    }, 2000)
    return () => clearTimeout(timer)
  }, [job, load, report])

  const change = async (action: () => Promise<unknown>) => {
    setError('')
    try {
      await action()
      await load()
      onChanged()
      return true
    } catch (e) {
      report(e)
      return false
    }
  }

  const post = async (text: string) => {
    const made = await api.post<{ job: Job | null }>(`/v1/cases/${caseId}/replies`, { text })
    setJob(made.job)
  }

  const add = (text: string) => change(() => post(text))

  /** For a form with its own place for the error. */
  const addOrFail = async (text: string) => {
    await post(text)
    await load()
  }

  const confirm = (replyId: string, classification: string) =>
    change(() => api.put(`/v1/replies/${replyId}/classification`, { classification }))

  return {
    replies,
    error,
    suggesting: !!job && WAITING.includes(job.status),
    add,
    addOrFail,
    confirm,
  }
}
