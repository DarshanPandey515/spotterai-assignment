import { useEffect, useRef, useState } from 'react'
import type { Capabilities, CorridorResponse, Route } from '../../api/types'
import { ApiError } from '../../api/client'
import { getCorridor } from '../../api/endpoints'

interface State {
  key: string
  data?: CorridorResponse
  error?: string
  slow?: boolean
}

export function useCorridor(
  route: Route | undefined,
  generation: number,
  load: number,
  capabilities: Capabilities | null,
) {
  const [state, setState] = useState<State | null>(null)
  const [attempt, setAttempt] = useState(0)
  const cache = useRef({
    generation,
    entries: new Map<string, CorridorResponse>(),
  })
  const spacing = capabilities?.limits.spacing_km.default ?? 50
  const offset = capabilities?.limits.offset_km.default ?? 25
  const key = `${generation}:${route?.id ?? 'none'}:${load}:${spacing}:${offset}`

  useEffect(() => {
    const controller = new AbortController()
    if (!route) return () => controller.abort()
    const start = window.setTimeout(() => {
      if (cache.current.generation !== generation)
        cache.current = { generation, entries: new Map() }
      const saved = cache.current.entries.get(key)
      if (saved) {
        setState({ key, data: saved })
        return
      }
      setState({ key })
      void getCorridor(
        {
          geometry: route.geometry,
          load_lb: load,
          spacing_km: spacing,
          offset_km: offset,
        },
        controller.signal,
      )
        .then((data) => {
          if (!controller.signal.aborted) {
            cache.current.entries.set(key, data)
            setState({ key, data })
          }
        })
        .catch((error: unknown) => {
          if (!controller.signal.aborted)
            setState({
              key,
              error:
                error instanceof ApiError
                  ? error.message
                  : 'Corridor weather could not be loaded.',
            })
        })
    }, 0)
    const slow = window.setTimeout(() => {
      if (!controller.signal.aborted)
        setState((current) =>
          current?.key === key && !current.data && !current.error
            ? { ...current, slow: true }
            : current,
        )
    }, 10000)
    return () => {
      window.clearTimeout(start)
      window.clearTimeout(slow)
      controller.abort()
    }
  }, [route, generation, load, spacing, offset, key, attempt])

  return {
    data: state?.key === key ? state.data : undefined,
    error: state?.key === key ? state.error : undefined,
    slow: state?.key === key && state.slow,
    pending:
      Boolean(route) && (state?.key !== key || (!state.data && !state.error)),
    retry: () => {
      cache.current.entries.delete(key)
      setState({ key })
      setAttempt((value) => value + 1)
    },
  }
}
