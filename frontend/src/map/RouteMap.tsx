import {
  useEffect,
  useImperativeHandle,
  useLayoutEffect,
  useRef,
  useState,
} from 'react'
import type { Ref } from 'react'
import maplibregl, {
  type GeoJSONSource,
  type Map as MapInstance,
} from 'maplibre-gl'
import type { FeatureCollection, Point } from 'geojson'
import 'maplibre-gl/dist/maplibre-gl.css'
import type { Route } from '../api/types'
import { installLayers } from './layers'
import { checkpointFeatures, emptyPoints, routeFeatures } from './sources'

export interface MapHandle {
  setFrame: (data: FeatureCollection<Point>) => void
}

interface Props {
  ref?: Ref<MapHandle>
  routes: Route[]
  generation: number
  selectedId: number | null
  onSelect: (id: number) => void
  onCheckpoint: (id: number, index: number) => void
}

export default function RouteMap({ ref, ...props }: Props) {
  const container = useRef<HTMLDivElement>(null)
  const map = useRef<MapInstance | null>(null)
  const latest = useRef(props)
  const frame = useRef<FeatureCollection<Point>>(emptyPoints)
  const fitted = useRef(-1)
  const [state, setState] = useState<'loading' | 'ready' | 'error'>('loading')
  const [attempt, setAttempt] = useState(0)

  function syncRoutes(instance: MapInstance, current: Props) {
    const source = instance.getSource('routes') as GeoJSONSource | undefined
    if (!source) return
    source.setData(routeFeatures(current.routes, current.selectedId))
    ;(instance.getSource('checkpoints') as GeoJSONSource).setData(
      checkpointFeatures(current.routes, current.selectedId),
    )
    if (fitted.current !== current.generation && current.routes.length) {
      fitted.current = current.generation
      const bounds = new maplibregl.LngLatBounds()
      current.routes.forEach((route) =>
        route.geometry.coordinates.forEach((coordinate) =>
          bounds.extend(coordinate as [number, number]),
        ),
      )
      instance.fitBounds(bounds, { padding: 56, duration: 0, maxZoom: 12 })
    }
  }

  useLayoutEffect(() => {
    latest.current = props
    if (map.current) syncRoutes(map.current, props)
  }, [props])

  useImperativeHandle(
    ref,
    () => ({
      setFrame(data) {
        frame.current = data
        const source = map.current?.getSource('corridor') as
          GeoJSONSource | undefined
        source?.setData(data)
      },
    }),
    [],
  )

  useEffect(() => {
    if (!container.current) return
    let instance: MapInstance
    let loaded = false
    let disposed = false
    const start = window.setTimeout(() => {
      try {
        instance = new maplibregl.Map({
          container: container.current!,
          style:
            import.meta.env.VITE_MAP_STYLE_URL ||
            'https://basemaps.cartocdn.com/gl/positron-gl-style/style.json',
          center: [-97, 39],
          zoom: 3.3,
          attributionControl: { compact: true },
        })
        map.current = instance
        instance.addControl(
          new maplibregl.NavigationControl({ showCompass: false }),
          'top-right',
        )
        instance.on('load', () => {
          if (disposed) return
          loaded = true
          installLayers(instance)
          syncRoutes(instance, latest.current)
          ;(instance.getSource('corridor') as GeoJSONSource).setData(
            frame.current,
          )
          setState('ready')
        })
        instance.on('error', () => {
          if (!disposed) setState('error')
        })
        instance.on('click', (event) => {
          if (!instance.getLayer('routes-hit')) return
          const features = instance.queryRenderedFeatures(event.point, {
            layers: ['checkpoints', 'routes-hit'],
          })
          const checkpoint = features.find(
            (feature) => feature.layer.id === 'checkpoints',
          )
          if (checkpoint)
            latest.current.onCheckpoint(
              Number(checkpoint.properties.routeId),
              Number(checkpoint.properties.index),
            )
          else if (features[0])
            latest.current.onSelect(Number(features[0].properties.routeId))
        })
        instance.on('mousemove', (event) => {
          if (!instance.getLayer('routes-hit')) return
          instance.getCanvas().style.cursor = instance.queryRenderedFeatures(
            event.point,
            { layers: ['checkpoints', 'routes-hit'] },
          ).length
            ? 'pointer'
            : ''
        })
      } catch {
        if (!disposed) setState('error')
      }
    }, 0)
    const deadline = window.setTimeout(() => {
      if (!loaded && !disposed) setState('error')
    }, 15000)
    const resize = new ResizeObserver(() => map.current?.resize())
    resize.observe(container.current)
    return () => {
      disposed = true
      window.clearTimeout(start)
      window.clearTimeout(deadline)
      resize.disconnect()
      map.current = null
      instance?.remove()
      fitted.current = -1
    }
  }, [attempt])

  return (
    <div
      className="relative h-[440px] overflow-hidden rounded-xl border border-ink/10 bg-ink/[0.025] sm:h-[560px] lg:h-[min(68vh,740px)]"
      role="region"
      aria-label="Route map"
    >
      <div className="absolute inset-0">
        <div ref={container} className="h-full w-full" />
      </div>
      <div className="pointer-events-none absolute top-4 left-4 rounded-lg border border-ink/10 bg-paper/95 px-3 py-2 text-xs text-ink/70">
        {props.routes.length
          ? `${props.routes.length} routes · select a line to inspect`
          : 'Compare a trip to show routes'}
      </div>
      {state === 'loading' && (
        <p
          role="status"
          className="absolute bottom-10 left-4 rounded-lg bg-paper px-3 py-2 text-xs"
        >
          Loading map…
        </p>
      )}
      {state === 'error' && (
        <div
          role="alert"
          className="absolute right-4 bottom-10 left-4 rounded-lg border border-ink/20 bg-paper p-4 text-xs"
        >
          <p>
            Map unavailable. Route summaries and checkpoint details are still
            available.
          </p>
          <button
            onClick={() => {
              setState('loading')
              setAttempt((value) => value + 1)
            }}
            className="mt-2 underline underline-offset-4"
          >
            Retry map
          </button>
        </div>
      )}
    </div>
  )
}
