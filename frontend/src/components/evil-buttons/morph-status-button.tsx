import * as React from 'react'
import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { Button } from '@ui-sdk/react/button'
import { cn } from '../../lib/classes'
export type MorphStatus = 'idle' | 'loading' | 'success' | 'error'
export interface MorphStatusButtonProps extends Omit<
  React.ButtonHTMLAttributes<HTMLButtonElement>,
  'onClick'
> {
  children?: React.ReactNode
  label?: React.ReactNode
  loadingLabel?: React.ReactNode
  successLabel?: React.ReactNode
  errorLabel?: React.ReactNode
  onClick?: (e: React.MouseEvent<HTMLButtonElement>) => void | Promise<unknown>
  status?: MorphStatus
  resetAfter?: number
}
const Spinner = () => (
  <svg
    xmlns="http://www.w3.org/2000/svg"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2.5"
    strokeLinecap="round"
    className="size-4 shrink-0 animate-spin motion-reduce:animate-none"
    aria-hidden
  >
    <path d="M21 12a9 9 0 1 1-6.219-8.56" />
  </svg>
)
const CheckIcon = () => (
  <svg
    xmlns="http://www.w3.org/2000/svg"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2.5"
    strokeLinecap="round"
    strokeLinejoin="round"
    className="size-4 shrink-0"
    aria-hidden
  >
    <path d="M20 6 9 17l-5-5" />
  </svg>
)
const XIcon = () => (
  <svg
    xmlns="http://www.w3.org/2000/svg"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2.5"
    strokeLinecap="round"
    strokeLinejoin="round"
    className="size-4 shrink-0"
    aria-hidden
  >
    <path d="M18 6 6 18" />
    <path d="m6 6 12 12" />
  </svg>
)
function textOf(node: React.ReactNode): string {
  if (node === null || node === undefined || typeof node === 'boolean') {
    return ''
  }
  if (typeof node === 'string' || typeof node === 'number') {
    return String(node)
  }
  if (Array.isArray(node)) return node.map(textOf).join('')
  if (
    React.isValidElement<{
      children?: React.ReactNode
    }>(node)
  ) {
    return textOf(node.props.children)
  }
  return ''
}
export const MorphStatusButton = React.forwardRef<
  HTMLButtonElement,
  MorphStatusButtonProps
>(
  (
    {
      children,
      label = 'Save changes',
      loadingLabel = 'Working…',
      successLabel = 'Done',
      errorLabel = 'Try again',
      onClick,
      status: controlledStatus,
      resetAfter = 1800,
      className,
      disabled,
      ...props
    },
    ref,
  ) => {
    const reduceMotion = useReducedMotion()
    const [internal, setInternal] = React.useState<MorphStatus>('idle')
    const resetTimeoutRef = React.useRef<number | null>(null)
    const isControlled = controlledStatus !== undefined
    const status = isControlled ? controlledStatus : internal
    const clearReset = () => {
      if (resetTimeoutRef.current !== null) {
        window.clearTimeout(resetTimeoutRef.current)
        resetTimeoutRef.current = null
      }
    }
    React.useEffect(() => () => clearReset(), [])
    const scheduleReset = () => {
      if (isControlled || resetAfter <= 0) return
      clearReset()
      resetTimeoutRef.current = window.setTimeout(() => {
        setInternal('idle')
      }, resetAfter)
    }
    const handleClick = (e: React.MouseEvent<HTMLElement>): void => {
      if (status === 'loading') return
      const result = onClick?.(e as React.MouseEvent<HTMLButtonElement>)
      if (isControlled || !(result instanceof Promise)) return
      clearReset()
      setInternal('loading')
      result
        .then(() => {
          setInternal('success')
          scheduleReset()
        })
        .catch(() => {
          setInternal('error')
          scheduleReset()
        })
    }
    const idleLabel = children ?? label
    const currentLabel: React.ReactNode =
      status === 'loading'
        ? loadingLabel
        : status === 'success'
          ? successLabel
          : status === 'error'
            ? errorLabel
            : idleLabel
    const icon =
      status === 'loading' ? (
        <Spinner />
      ) : status === 'success' ? (
        <CheckIcon />
      ) : status === 'error' ? (
        <XIcon />
      ) : null
    const widest = [
      idleLabel,
      loadingLabel,
      successLabel,
      errorLabel,
    ].reduce<React.ReactNode>(
      (widestNode, candidate) =>
        textOf(candidate).length > textOf(widestNode).length
          ? candidate
          : widestNode,
      '',
    )
    return (
      <Button
        ref={ref}
        type="button"
        onClick={handleClick}
        disabled={disabled}
        aria-disabled={status === 'loading' || undefined}
        aria-live="polite"
        aria-busy={status === 'loading'}
        data-state={status}
        className={cn(
          'relative inline-flex h-9 cursor-pointer items-center justify-center overflow-hidden rounded-[10px] px-4 text-sm font-medium text-neutral-50 outline-none select-none dark:text-neutral-900',
          'bg-linear-to-b from-[#353535] to-[#272727] shadow-[0_0_0_1px_rgb(0_0_0/0.9)] dark:from-white dark:to-neutral-200 dark:shadow-[0_0_0_1px_rgb(255_255_255/0.9)]',
          'transition-[scale,filter,box-shadow,color] duration-300 ease-[cubic-bezier(0.34,1.35,0.64,1)] hover:brightness-110 dark:hover:brightness-95',
          'active:scale-[0.97] active:brightness-95 active:duration-100 active:ease-out motion-reduce:active:scale-100 dark:active:brightness-90',
          'focus-visible:ring-2 focus-visible:ring-ink focus-visible:ring-offset-2 focus-visible:ring-offset-paper disabled:cursor-not-allowed disabled:opacity-50',
          status === 'loading' &&
            'cursor-not-allowed text-neutral-50/70 hover:brightness-100 active:scale-100 active:brightness-100 disabled:opacity-100 dark:text-neutral-900/70 dark:hover:brightness-100 dark:active:brightness-100',
          status === 'error' &&
            'text-red-300 shadow-[0_0_0_1px_rgb(0_0_0/0.9),inset_0_0_0_1px_rgb(248_113_113/0.35)] dark:text-red-600 dark:shadow-[0_0_0_1px_rgb(255_255_255/0.9),inset_0_0_0_1px_rgb(220_38_38/0.4)]',
          className,
        )}
        {...props}
      >
        <span aria-hidden className="invisible inline-flex items-center gap-2">
          <span className="size-4" />
          {widest}
        </span>

        <span className="absolute inset-0 flex items-center justify-center">
          <AnimatePresence initial={false} mode="wait">
            <motion.span
              key={status}
              initial={reduceMotion ? false : { y: 8, opacity: 0 }}
              animate={{ y: 0, opacity: 1 }}
              exit={
                reduceMotion
                  ? undefined
                  : { y: -8, opacity: 0, transition: { duration: 0.12 } }
              }
              transition={{ duration: 0.16 }}
              className="inline-flex items-center gap-2 whitespace-nowrap"
            >
              {icon ? (
                <motion.span
                  initial={reduceMotion ? false : { scale: 0.4 }}
                  animate={{ scale: 1 }}
                  transition={{ type: 'spring', stiffness: 380, damping: 22 }}
                  className="inline-flex size-4 items-center justify-center"
                >
                  {icon}
                </motion.span>
              ) : null}
              {currentLabel}
            </motion.span>
          </AnimatePresence>
        </span>
      </Button>
    )
  },
)
MorphStatusButton.displayName = 'MorphStatusButton'
export default MorphStatusButton
