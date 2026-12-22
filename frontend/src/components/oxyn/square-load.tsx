import { useEffect, useRef, useState } from 'react'
import type { CSSProperties, HTMLAttributes } from 'react'
export interface SquareLoadProps extends Omit<
  HTMLAttributes<HTMLDivElement>,
  'color'
> {
  dotShape?: 'round' | 'square'
  dotSize?: number
  scale?: number
  density?: number
  size?: number
  duration?: number
  gap?: number
  ringWidth?: number
  direction?: 'out' | 'in'
  color?: string
  minOpacity?: number
  paused?: boolean
  label?: string
}

type Settings = SheetSettings &
  Required<
    Pick<SquareLoadProps, 'duration' | 'gap' | 'ringWidth' | 'direction'>
  >
function targetsOf(s: Settings) {
  return { ...sheetTargets(s), ...loadMotion.targets(s) }
}

function scene() {
  return sheetScene(loadMotion)
}

const shape = sheetShape('square')
export function SquareLoad({
  dotShape = 'round',
  dotSize = 2.5,
  scale = 1.5,
  density = 11,
  size = 160,
  duration = 1.2,
  gap = 0.3,
  ringWidth = 0.35,
  direction = 'out',
  color = '#e4e4e7',
  minOpacity = 0.25,
  paused = false,
  label = 'Thinking',
  ...rest
}: SquareLoadProps) {
  const settings: Settings = {
    dotShape,
    dotSize,
    scale,
    density,
    size,
    duration,
    gap,
    ringWidth,
    direction,
    color,
    minOpacity,
    paused,
  }
  return (
    <LoaderCanvas
      settings={settings}
      targets={targetsOf}
      shape={shape}
      settle={sheetSettle}
      scene={scene}
      label={label}
      {...rest}
    />
  )
}

export default SquareLoad
const SETTLE = 0.12
const FADE_SETTLE = 0.075
const BLEND_SETTLE = 0.15
const STOP_SETTLE = 0.15
const START_SETTLE = 0.2
type Glide = {
  value: number
  velocity: number
  target: number
}

function glide(value: number): Glide {
  return { value, velocity: 0, target: value }
}

function snap(g: Glide) {
  g.value = g.target
  g.velocity = 0
}

function stepGlide(g: Glide, dt: number, time: number) {
  if (g.value === g.target && g.velocity === 0) return false
  const omega = 2 / time
  const x = omega * dt
  const decay = 1 / (1 + x + 0.48 * x * x + 0.235 * x * x * x)
  const change = g.value - g.target
  const temp = (g.velocity + omega * change) * dt
  g.velocity = (g.velocity - omega * temp) * decay
  g.value = g.target + (change + temp) * decay
  if (Math.abs(g.value - g.target) < 1e-3 && Math.abs(g.velocity) < 1e-3)
    snap(g)
  return true
}

type Values<K extends string> = Record<K | 'size' | 'rate', number>
interface Frame<S, K extends string, L> {
  settings: S
  v: Values<K>
  layers: {
    shape: L
    fade: number
  }[]
  size: number
  reduced: boolean
}

interface Scene<S, K extends string, L> {
  advance?(dt: number, frame: Frame<S, K, L>): void
  draw(ctx: CanvasRenderingContext2D, frame: Frame<S, K, L>): void
}

interface LoaderCanvasProps<
  S extends {
    size: number
    paused: boolean
  },
  K extends string,
  L,
> extends Omit<HTMLAttributes<HTMLDivElement>, 'color'> {
  settings: S
  targets: (s: NoInfer<S>) => Record<K, number>
  shape?: {
    key: (s: NoInfer<S>) => string
    build: (s: NoInfer<S>) => L
    morph?: (from: L, to: L, fade: number) => void
    settle?: number
  }
  settle?: Partial<Record<NoInfer<K> | 'size', number>>
  pause?: {
    stop: number
    start: number
  }
  scene: () => Scene<NoInfer<S>, K, L>
  label: string
}

function LoaderCanvas<
  S extends {
    size: number
    paused: boolean
  },
  K extends string,
  L,
>({
  settings,
  targets,
  shape,
  settle,
  pause,
  scene,
  label,
  className,
  style,
  ...rest
}: LoaderCanvasProps<S, K, L>) {
  const wrapperRef = useRef<HTMLDivElement>(null)
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const [initialSize] = useState(settings.size)
  const latest = useRef({ settings, targets, shape, settle, pause, scene })
  const wakeRef = useRef<(() => void) | null>(null)
  useEffect(() => {
    latest.current = { settings, targets, shape, settle, pause, scene }
    wakeRef.current?.()
  })
  useEffect(() => {
    const wrapper = wrapperRef.current
    const canvas = canvasRef.current
    const ctx = canvas?.getContext('2d')
    if (!wrapper || !canvas || !ctx) return
    const dpr = Math.min(window.devicePixelRatio || 1, 3)
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)')
    const { settings: first, shape: shapeOf, scene: makeScene } = latest.current
    const sceneNow = makeScene()
    const glides = {} as Record<string, Glide>
    const v = {} as Values<K>
    let shapes = shapeOf
      ? [
          {
            key: shapeOf.key(first),
            shape: shapeOf.build(first),
            fade: glide(1),
          },
        ]
      : []
    const frameInfo: Frame<S, K, L> = {
      settings: first,
      v,
      layers: [],
      size: 1,
      reduced: reduceMotion.matches,
    }
    let shownSize = -1
    let frame = 0
    let last = 0
    let onScreen = false
    const visible = () => onScreen && document.visibilityState === 'visible'
    const targetsNow = () => {
      const { settings: s, targets } = latest.current
      return { ...targets(s), size: s.size, rate: s.paused ? 0 : 1 } as Record<
        string,
        number
      >
    }
    for (const [k, value] of Object.entries(targetsNow()))
      glides[k] = glide(value)
    const glideKeys = Object.keys(glides)
    const glideList = glideKeys.map((k) => glides[k])
    const layers: {
      shape: L
      fade: number
    }[] = []
    frameInfo.layers = layers
    const read = () => {
      for (let i = 0; i < glideKeys.length; i++)
        (v as Record<string, number>)[glideKeys[i]] = glideList[i].value
      frameInfo.settings = latest.current.settings
      layers.length = shapes.length
      for (let i = 0; i < shapes.length; i++) {
        const layer = (layers[i] ??= { shape: shapes[i].shape, fade: 0 })
        layer.shape = shapes[i].shape
        layer.fade = shapes[i].fade.value
      }
      frameInfo.size = Math.max(1, v.size)
      frameInfo.reduced = reduceMotion.matches
    }
    const sync = () => {
      const { settings: s, shape: shapeOf } = latest.current
      for (const [k, value] of Object.entries(targetsNow()))
        glides[k].target = value
      if (shapeOf) {
        const key = shapeOf.key(s)
        if (key !== shapes[shapes.length - 1].key) {
          for (const shape of shapes) shape.fade.target = 0
          const fade = glide(0)
          fade.target = 1
          const prev = shapes[shapes.length - 1]
          const next = { key, shape: shapeOf.build(s), fade }
          shapeOf.morph?.(prev.shape, next.shape, prev.fade.value)
          shapes.push(next)
        }
      }
      if (reduceMotion.matches) {
        glides.rate.target = 0
        for (const g of Object.values(glides)) snap(g)
        for (const shape of shapes) snap(shape.fade)
      }
    }
    const draw = () => {
      read()
      const size = frameInfo.size
      if (size !== shownSize) {
        shownSize = size
        wrapper.style.width = wrapper.style.height = `${size}px`
        canvas.style.width = canvas.style.height = `${size}px`
        const px = Math.round(size * dpr)
        if (canvas.width !== px || canvas.height !== px)
          canvas.width = canvas.height = px
      }
      ctx.setTransform(canvas.width / size, 0, 0, canvas.width / size, 0, 0)
      ctx.clearRect(0, 0, size, size)
      sceneNow.draw(ctx, frameInfo)
      ctx.globalAlpha = 1
    }
    const tick = (now: number) => {
      const dt = last ? Math.min(0.1, (now - last) / 1000) : 0
      last = now
      let moving = false
      const times: Partial<Record<string, number>> = latest.current.settle ?? {}
      const pauseTimes = latest.current.pause
      for (let i = 0; i < glideKeys.length; i++) {
        const k = glideKeys[i]
        const g = glideList[i]
        const time =
          k === 'rate'
            ? g.target > 0
              ? (pauseTimes?.start ?? START_SETTLE)
              : (pauseTimes?.stop ?? STOP_SETTLE)
            : (times[k] ?? SETTLE)
        if (stepGlide(g, dt, time)) moving = true
      }
      const shapeSettle = latest.current.shape?.settle ?? BLEND_SETTLE
      let gone = false
      for (const shape of shapes) {
        if (stepGlide(shape.fade, dt, shapeSettle)) moving = true
        if (shape.fade.target <= 0 && shape.fade.value <= 0) gone = true
      }
      if (gone)
        shapes = shapes.filter(
          (shape) => shape.fade.target > 0 || shape.fade.value > 0,
        )
      if (sceneNow.advance) {
        read()
        sceneNow.advance(dt, frameInfo)
      }
      draw()
      frame =
        visible() && (moving || glides.rate.value > 0)
          ? requestAnimationFrame(tick)
          : 0
    }
    const wake = () => {
      sync()
      if (frame || !visible()) return
      last = 0
      frame = requestAnimationFrame(tick)
    }
    const sleepOrWake = () => {
      if (visible()) wake()
      else {
        cancelAnimationFrame(frame)
        frame = 0
      }
    }
    const observer = new IntersectionObserver(
      (entries) => {
        onScreen = entries[entries.length - 1].isIntersecting
        sleepOrWake()
      },
      { rootMargin: '64px' },
    )
    observer.observe(wrapper)
    wakeRef.current = wake
    reduceMotion.addEventListener('change', wake)
    document.addEventListener('visibilitychange', sleepOrWake)
    sync()
    return () => {
      cancelAnimationFrame(frame)
      wakeRef.current = null
      observer.disconnect()
      reduceMotion.removeEventListener('change', wake)
      document.removeEventListener('visibilitychange', sleepOrWake)
    }
  }, [])
  const wrapperStyle: CSSProperties = {
    width: initialSize,
    height: initialSize,
    ...style,
  }
  return (
    <div
      ref={wrapperRef}
      role="status"
      aria-label={label}
      className={className}
      style={wrapperStyle}
      {...rest}
    >
      <canvas
        ref={canvasRef}
        style={{ width: initialSize, height: initialSize, display: 'block' }}
      />
    </div>
  )
}

let probe: CanvasRenderingContext2D | null = null
function parseColor(color: string): [number, number, number, number] {
  probe ??= document
    .createElement('canvas')
    .getContext('2d', { willReadFrequently: true })
  if (!probe) return [228, 228, 231, 1]
  probe.clearRect(0, 0, 1, 1)
  probe.fillStyle = '#000'
  probe.fillStyle = color
  probe.fillRect(0, 0, 1, 1)
  const [r, g, b, a] = probe.getImageData(0, 0, 1, 1).data
  return [r, g, b, a / 255]
}

function colorTargets(color: string) {
  const [red, green, blue, alpha] = parseColor(color)
  return { red, green, blue, alpha }
}

function rgb(v: { red: number; green: number; blue: number }) {
  return `rgb(${v.red} ${v.green} ${v.blue})`
}

type SheetLayout = 'square' | 'circle'
type SheetDot = {
  u: number
  v: number
  d: number
  row: number
  col: number
  rows: number
}

interface SheetSettings {
  dotShape: 'round' | 'square'
  dotSize: number
  scale: number
  density: number
  size: number
  color: string
  minOpacity: number
  paused: boolean
}

function buildSheet(layout: SheetLayout, n: number) {
  const dots: SheetDot[] = []
  if (layout === 'circle') {
    const rings = Math.max(1, Math.round((n - 1) / 2))
    dots.push({ u: 0, v: 0, d: 0, row: 0, col: 0, rows: rings + 1 })
    for (let k = 1; k <= rings; k++) {
      const r = k / rings
      const count = Math.round(2 * Math.PI * k)
      for (let j = 0; j < count; j++) {
        const a = (j / count) * Math.PI * 2 - Math.PI / 2
        dots.push({
          u: Math.cos(a) * r,
          v: Math.sin(a) * r,
          d: r,
          row: k,
          col: j / count,
          rows: rings + 1,
        })
      }
    }
    return dots
  }
  for (let row = 0; row < n; row++) {
    for (let col = 0; col < n; col++) {
      const u = (col / (n - 1)) * 2 - 1
      const v = (row / (n - 1)) * 2 - 1
      dots.push({
        u,
        v,
        d: Math.max(Math.abs(u), Math.abs(v)),
        row,
        col: col / n,
        rows: n,
      })
    }
  }
  return dots
}

function fillDot(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  r: number,
  round: number,
) {
  if (round >= 1) {
    ctx.beginPath()
    ctx.arc(x, y, r, 0, Math.PI * 2)
    ctx.fill()
  } else if (round <= 0 || !ctx.roundRect) {
    ctx.fillRect(x - r, y - r, r * 2, r * 2)
  } else {
    ctx.beginPath()
    ctx.roundRect(x - r, y - r, r * 2, r * 2, r * round)
    ctx.fill()
  }
}

function sheetTargets(s: SheetSettings) {
  return {
    ...colorTargets(s.color),
    dotSize: s.dotSize,
    scale: s.scale,
    minOpacity: s.minOpacity,
    round: s.dotShape === 'round' ? 1 : 0,
  }
}

type SheetKey = keyof ReturnType<typeof sheetTargets>
const sheetSettle = {
  red: FADE_SETTLE,
  green: FADE_SETTLE,
  blue: FADE_SETTLE,
  alpha: FADE_SETTLE,
  minOpacity: FADE_SETTLE,
  round: BLEND_SETTLE,
  inward: BLEND_SETTLE,
  leftward: BLEND_SETTLE,
  mix_think: BLEND_SETTLE,
  mix_idle: BLEND_SETTLE,
  mix_process: BLEND_SETTLE,
  mix_load: BLEND_SETTLE,
  mix_read: BLEND_SETTLE,
  mix_edit: BLEND_SETTLE,
  mix_ping: BLEND_SETTLE,
  mix_stream: BLEND_SETTLE,
  mix_plan: BLEND_SETTLE,
  mix_upload: BLEND_SETTLE,
  mix_await: BLEND_SETTLE,
  mix_search: BLEND_SETTLE,
}

function sheetShape(layout: SheetLayout) {
  const rows = (s: SheetSettings) => Math.max(3, Math.round(s.density))
  return {
    key: (s: SheetSettings) => String(rows(s)),
    build: (s: SheetSettings) => buildSheet(layout, rows(s)),
  }
}

interface SheetMotion<K extends string> {
  cycle(v: Values<K | SheetKey>): number
  swell(t: number, v: Values<K | SheetKey>): (dot: SheetDot) => number
}

function sheetClock<K extends string>(motion: SheetMotion<K>) {
  let phase = 0
  return {
    advance(dt: number, v: Values<K | SheetKey>) {
      phase = (phase + (dt * v.rate) / motion.cycle(v)) % 1
    },
    swellOf(v: Values<K | SheetKey>) {
      return motion.swell(phase * motion.cycle(v), v)
    },
  }
}

function drawSheet(
  ctx: CanvasRenderingContext2D,
  { v, layers, size }: Frame<SheetSettings, SheetKey, SheetDot[]>,
  swellOf: (dot: SheetDot) => number,
) {
  const dotSize = Math.max(0, v.dotSize)
  const scale = v.scale
  const minOpacity = v.minOpacity
  const round = v.round
  const center = size / 2
  const reach = center - (dotSize * Math.max(1, scale)) / 2
  ctx.fillStyle = rgb(v)
  for (const { shape, fade } of layers) {
    const alpha = v.alpha * fade
    for (const dot of shape) {
      const s = swellOf(dot)
      const r = (dotSize / 2) * (1 + (scale - 1) * s)
      ctx.globalAlpha = alpha * (minOpacity + (1 - minOpacity) * s)
      fillDot(ctx, center + dot.u * reach, center + dot.v * reach, r, round)
    }
  }
}

function sheetScene<K extends string>(
  motion: SheetMotion<K>,
): Scene<SheetSettings, K | SheetKey, SheetDot[]> {
  const clock = sheetClock(motion)
  return {
    advance(dt, { v }) {
      clock.advance(dt, v)
    },
    draw(ctx, frame) {
      drawSheet(ctx, frame, clock.swellOf(frame.v))
    },
  }
}

function cubicBezier(x1: number, y1: number, x2: number, y2: number) {
  const ax = 3 * x1 - 3 * x2 + 1
  const bx = 3 * x2 - 6 * x1
  const cx = 3 * x1
  const ay = 3 * y1 - 3 * y2 + 1
  const by = 3 * y2 - 6 * y1
  const cy = 3 * y1
  const curveX = (s: number) => ((ax * s + bx) * s + cx) * s
  const curveY = (s: number) => ((ay * s + by) * s + cy) * s
  const slopeX = (s: number) => (3 * ax * s + 2 * bx) * s + cx
  return (t: number) => {
    if (t <= 0) return 0
    if (t >= 1) return 1
    let s = t
    for (let i = 0; i < 6; i++) {
      const dx = curveX(s) - t
      const slope = slopeX(s)
      if (Math.abs(dx) < 1e-6) return curveY(s)
      if (Math.abs(slope) < 1e-6) break
      s -= dx / slope
    }
    let lo = 0
    let hi = 1
    s = t
    for (let i = 0; i < 20; i++) {
      const x = curveX(s)
      if (Math.abs(x - t) < 1e-6) break
      if (x < t) lo = s
      else hi = s
      s = (lo + hi) / 2
    }
    return curveY(s)
  }
}

const easeInOut = cubicBezier(0.77, 0, 0.175, 1)
interface ThinkSettings {
  duration: number
  gap: number
  ringWidth: number
  direction: 'out' | 'in'
}

const thinkMotion = {
  targets(s: ThinkSettings) {
    return {
      duration: s.duration,
      gap: s.gap,
      ringWidth: s.ringWidth,
      inward: s.direction === 'in' ? 1 : 0,
    }
  },
  cycle: (v) => Math.max(0.05, v.duration) + Math.max(0, v.gap),
  swell: (t, v) => {
    const turn = Math.max(0.05, v.duration)
    const width = Math.max(0.05, v.ringWidth)
    const inward = v.inward
    const ring = t < turn ? -width + (t / turn) * (1 + 2 * width) : Infinity
    return ({ d }) => {
      const distance = d + (1 - 2 * d) * inward
      const x = Math.abs(distance - ring) / width
      return x < 1 ? 0.5 + 0.5 * Math.cos(Math.PI * x) : 0
    }
  },
} satisfies SheetMotion<'duration' | 'gap' | 'ringWidth' | 'inward'> & {
  targets: unknown
}

const loadMotion = {
  targets: thinkMotion.targets,
  cycle: (v) => 2 * Math.max(0.05, v.duration) + Math.max(0, v.gap),
  swell: (t, v) => {
    const turn = Math.max(0.05, v.duration)
    const width = Math.max(0.05, v.ringWidth)
    const inward = v.inward
    const emptying = t >= turn
    const local = emptying ? t - turn : t
    const front =
      local < turn ? -width + (local / turn) * (1 + 2 * width) : -Infinity
    return ({ d }) => {
      if (front === -Infinity) return 0
      const distance = d + (1 - 2 * d) * inward
      const x = Math.min(1, Math.max(0, (front - distance) / width + 0.5))
      const passed = easeInOut(x)
      return emptying ? 1 - passed : passed
    }
  },
} satisfies SheetMotion<'duration' | 'gap' | 'ringWidth' | 'inward'> & {
  targets: unknown
}
