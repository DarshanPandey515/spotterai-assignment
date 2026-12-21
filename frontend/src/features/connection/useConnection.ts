import { useEffect, useState } from 'react'
import { getCapabilities } from '../../api/endpoints'
import type { Capabilities } from '../../api/types'
import { warmup, type ConnectionStatus } from './warmup'

export function useConnection() {
  const [status, setStatus] = useState<ConnectionStatus>('checking')
  const [capabilities, setCapabilities] = useState<Capabilities | null>(null)
  const [capabilityError, setCapabilityError] = useState('')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    const start = window.setTimeout(() => {
      void warmup(controller.signal, setStatus)
      void getCapabilities(controller.signal)
        .then((data) => {
          if (!controller.signal.aborted) {
            setCapabilities(data)
            setCapabilityError('')
          }
        })
        .catch(() => {
          if (!controller.signal.aborted)
            setCapabilityError(
              'Options could not be loaded. You can retry or submit for server validation.',
            )
        })
    }, 0)
    return () => {
      window.clearTimeout(start)
      controller.abort()
    }
  }, [attempt])

  return {
    status,
    capabilities,
    capabilityError,
    retry: () => {
      setStatus('checking')
      setCapabilityError('')
      setAttempt((value) => value + 1)
    },
  }
}
