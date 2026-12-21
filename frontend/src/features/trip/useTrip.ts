import { useEffect, useRef, useState } from 'react'
import { ApiError } from '../../api/client'
import { assessTrip } from '../../api/endpoints'
import type { TripRequest, TripResponse } from '../../api/types'

export interface Assessment {
  generation: number
  input: TripRequest
  result: TripResponse
}

export function useTrip() {
  const [assessment, setAssessment] = useState<Assessment | null>(null)
  const [pending, setPending] = useState(false)
  const [slow, setSlow] = useState(false)
  const [error, setError] = useState<ApiError | null>(null)
  const active = useRef<AbortController | null>(null)
  const sequence = useRef(0)

  useEffect(
    () => () => {
      active.current?.abort()
    },
    [],
  )

  async function submit(input: TripRequest) {
    active.current?.abort()
    const controller = new AbortController()
    active.current = controller
    const generation = ++sequence.current
    setPending(true)
    setSlow(false)
    setError(null)
    const timer = window.setTimeout(() => setSlow(true), 10000)
    try {
      const result = await assessTrip(input, controller.signal)
      if (controller.signal.aborted || generation !== sequence.current) return
      setAssessment({ generation, input, result })
    } catch (failure) {
      if (!controller.signal.aborted && generation === sequence.current) {
        setError(
          failure instanceof ApiError
            ? failure
            : new ApiError(0, {
                code: 'request_failed',
                message: 'The request could not be completed.',
                fields: {},
              }),
        )
      }
    } finally {
      window.clearTimeout(timer)
      if (!controller.signal.aborted && generation === sequence.current) {
        setPending(false)
        setSlow(false)
      }
    }
  }

  return { assessment, pending, slow, error, submit }
}
