import * as React from 'react'
import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { CalendarDays } from 'lucide-react'
import { cn } from '../../lib/classes'
import { Calendar, type CalendarOptions, type DateRange } from './calendar'
function useControllableState<T>(
  value: T | undefined,
  defaultValue: T,
  onChange?: (value: T) => void,
): [T, (next: T) => void] {
  const [internal, setInternal] = React.useState<T>(defaultValue)
  const controlled = value !== undefined
  const current = controlled ? (value as T) : internal
  const onChangeRef = React.useRef(onChange)
  React.useEffect(() => {
    onChangeRef.current = onChange
  })
  const set = React.useCallback(
    (next: T) => {
      if (!controlled) setInternal(next)
      onChangeRef.current?.(next)
    },
    [controlled],
  )
  return [current, set]
}

type Side = 'bottom' | 'top'
type CloseReason = 'escape' | 'outside'
function usePopover({
  open,
  onClose,
  rootRef,
  height = 340,
  side: preferredSide = 'auto',
}: {
  open: boolean
  onClose: (reason: CloseReason) => void
  rootRef: React.RefObject<HTMLElement | null>
  height?: number
  side?: Side | 'auto'
}) {
  const [side, setSide] = React.useState<Side>('bottom')
  React.useLayoutEffect(() => {
    if (!open || !rootRef.current) return
    const frame = requestAnimationFrame(() => {
      if (preferredSide && preferredSide !== 'auto') {
        setSide(preferredSide)
        return
      }
      const rect = rootRef.current?.getBoundingClientRect()
      if (!rect) return
      const below = window.innerHeight - rect.bottom
      setSide(
        window.innerWidth >= 640 && below < height && rect.top >= height
          ? 'top'
          : 'bottom',
      )
    })
    return () => cancelAnimationFrame(frame)
  }, [open, height, rootRef, preferredSide])
  React.useEffect(() => {
    if (!open) return
    const onDown = (e: PointerEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) onClose('outside')
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose('escape')
    }
    document.addEventListener('pointerdown', onDown)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('pointerdown', onDown)
      document.removeEventListener('keydown', onKey)
    }
  }, [open, onClose, rootRef])
  return side
}

const popoverMotion = (side: Side, align: 'start' | 'end' = 'start') =>
  ({
    initial: { opacity: 0, scale: 0.96 },
    animate: { opacity: 1, scale: 1 },
    exit: { opacity: 0, scale: 0.97, transition: { duration: 0.1 } },
    transition: { type: 'spring', stiffness: 520, damping: 38, mass: 0.7 },
    style: {
      transformOrigin: `${side === 'top' ? 'bottom' : 'top'} ${align === 'end' ? 'right' : 'left'}`,
    },
  }) as const
const fmt = (d: Date, locale?: string) =>
  new Intl.DateTimeFormat(locale, { dateStyle: 'medium' }).format(d)
function PickerShell({
  text,
  placeholder,
  align = 'start',
  side: preferredSide = 'auto',
  disabled,
  className,
  children,
  triggerProps,
  selection,
}: {
  text: string | null
  placeholder: string
  align?: 'start' | 'end'
  side?: Side | 'auto'
  disabled?: boolean
  className?: string
  children: React.ReactNode
  selection?: Date | null
  triggerProps?: React.ButtonHTMLAttributes<HTMLButtonElement>
}) {
  const reduceMotion = useReducedMotion()
  const [open, setOpen] = React.useState(false)
  const rootRef = React.useRef<HTMLDivElement>(null)
  const triggerRef = React.useRef<HTMLButtonElement>(null)
  const timer = React.useRef<number | undefined>(undefined)
  const side = usePopover({
    open,
    rootRef,
    height: 340,
    side: preferredSide,
    onClose: (reason) => {
      setOpen(false)
      if (reason === 'escape') triggerRef.current?.focus()
    },
  })
  const close = React.useCallback(() => {
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => {
      const a = document.activeElement
      setOpen(false)
      if (!a || a === document.body || rootRef.current?.contains(a))
        triggerRef.current?.focus()
    }, 160)
  }, [])
  React.useEffect(() => () => window.clearTimeout(timer.current), [])
  const previousSelection = React.useRef(selection)
  React.useEffect(() => {
    if (open && previousSelection.current !== selection) close()
    previousSelection.current = selection
  }, [selection, open, close])
  return (
    <div
      ref={rootRef}
      className={cn('relative inline-block w-64 max-w-full', className)}
    >
      <button
        ref={triggerRef}
        {...triggerProps}
        type="button"
        disabled={disabled}
        aria-haspopup="dialog"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className={cn(
          'flex h-9 w-full items-center gap-2 rounded-lg border border-ink/15 bg-paper px-2.5 text-left text-sm shadow-none outline-none transition-colors hover:border-transparent focus:border-transparent active:border-transparent hover:bg-ink/[0.025] focus-visible:bg-ink/5 focus-visible:outline-none disabled:opacity-50',
          open && 'border-transparent bg-ink/5',
        )}
      >
        <CalendarDays className="size-3.5 shrink-0 text-neutral-400" />
        <span
          className={cn(
            'truncate',
            text
              ? 'text-neutral-900 dark:text-neutral-100'
              : 'text-neutral-400 dark:text-neutral-500',
          )}
        >
          {text ?? placeholder}
        </span>
      </button>

      <AnimatePresence>
        {open && (
          <motion.div
            role="dialog"
            aria-label="Choose date"
            {...(reduceMotion
              ? {
                  initial: false,
                  animate: { opacity: 1 },
                  exit: { opacity: 0 },
                  transition: { duration: 0 },
                }
              : popoverMotion(side, align))}
            className={cn(
              'absolute z-50 w-max max-w-[calc(100vw-2rem)] rounded-xl border border-neutral-200 bg-white shadow-lg shadow-neutral-900/5 dark:border-neutral-800 dark:bg-neutral-950 dark:shadow-black/40',
              side === 'top' ? 'bottom-full mb-2' : 'top-full mt-2',
              align === 'end' ? 'right-0' : 'left-0',
            )}
          >
            {children}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

export interface DatePickerProps extends CalendarOptions {
  triggerProps?: React.ButtonHTMLAttributes<HTMLButtonElement>
  value?: Date | null
  defaultValue?: Date | null
  onChange?: (date: Date | null) => void
  placeholder?: string
  align?: 'start' | 'end'
  side?: Side | 'auto'
  disabled?: boolean
  className?: string
}

export function DatePicker({
  triggerProps,
  value,
  defaultValue = null,
  onChange,
  placeholder = 'Pick a date',
  align,
  side,
  disabled,
  className,
  ...calendar
}: DatePickerProps) {
  const [date, setDate] = useControllableState<Date | null>(
    value,
    defaultValue,
    onChange,
  )
  return (
    <PickerShell
      triggerProps={triggerProps}
      selection={date}
      text={date ? fmt(date, calendar.locale) : null}
      placeholder={placeholder}
      align={align}
      side={side}
      disabled={disabled}
      className={className}
    >
      <Calendar mode="single" value={date} onChange={setDate} {...calendar} />
    </PickerShell>
  )
}

export interface DateRangePickerProps extends CalendarOptions {
  value?: DateRange
  defaultValue?: DateRange
  onChange?: (range: DateRange) => void
  placeholder?: string
  align?: 'start' | 'end'
  side?: Side | 'auto'
  disabled?: boolean
  className?: string
}

export function DateRangePicker({
  value,
  defaultValue = { from: null, to: null },
  onChange,
  placeholder = 'Pick a range',
  align,
  side,
  disabled,
  className,
  ...calendar
}: DateRangePickerProps) {
  const [range, setRange] = useControllableState<DateRange>(
    value,
    defaultValue,
    onChange,
  )
  const text = range.from
    ? `${fmt(range.from, calendar.locale)} – ${range.to ? fmt(range.to, calendar.locale) : '…'}`
    : null
  return (
    <PickerShell
      selection={range.to}
      text={text}
      placeholder={placeholder}
      align={align}
      side={side}
      disabled={disabled}
      className={cn('w-72', className)}
    >
      <Calendar mode="range" value={range} onChange={setRange} {...calendar} />
    </PickerShell>
  )
}
