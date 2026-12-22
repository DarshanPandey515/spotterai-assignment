import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { TripForm } from '../features/trip/TripForm'
import { ConnectionStatus } from '../components/ConnectionStatus'
import { capabilities } from './fixtures/api'

vi.mock('../components/oxyn/square-load', () => ({
  SquareLoad: () => <span data-testid="connection-loader" />,
}))

afterEach(() => vi.unstubAllGlobals())

it('shows the sourced warmup visual then a settled connected state', () => {
  const retry = vi.fn()
  const { rerender } = render(
    <ConnectionStatus status="checking" error="" retry={retry} />,
  )
  expect(screen.getByTestId('connection-loader')).toBeInTheDocument()
  expect(screen.getByRole('status')).toHaveTextContent('Connecting')
  rerender(<ConnectionStatus status="ready" error="" retry={retry} />)
  expect(screen.queryByTestId('connection-loader')).not.toBeInTheDocument()
  expect(screen.getByRole('status')).toHaveTextContent('Connected')
  rerender(<ConnectionStatus status="unavailable" error="" retry={retry} />)
  fireEvent.click(screen.getByRole('button', { name: 'Retry' }))
  expect(retry).toHaveBeenCalledOnce()
})

it('uses the controlled morph button while preserving form validation and duplicate-submit protection', async () => {
  const onSubmit = vi.fn()
  const props = {
    capabilities,
    blocked: false,
    pending: false,
    error: null,
    onSubmit,
  }
  const { rerender } = render(<TripForm {...props} />)
  const button = screen.getByRole('button', { name: 'Compare routes' })
  expect(button).toHaveAttribute('data-state', 'idle')
  fireEvent.click(button)
  expect(onSubmit).not.toHaveBeenCalled()
  await waitFor(() => expect(screen.getByLabelText('Origin')).toHaveFocus())
  fireEvent.change(screen.getByLabelText('Origin'), {
    target: { value: 'Chicago' },
  })
  fireEvent.change(screen.getByLabelText('Destination'), {
    target: { value: 'Denver' },
  })
  fireEvent.change(screen.getByLabelText('Load (lb)'), {
    target: { value: '40000' },
  })
  fireEvent.submit(button.closest('form')!)
  expect(onSubmit).toHaveBeenCalledOnce()
  rerender(<TripForm {...props} pending />)
  expect(button).toHaveAttribute('data-state', 'loading')
  expect(button).toHaveAttribute('aria-busy', 'true')
  fireEvent.submit(button.closest('form')!)
  expect(onSubmit).toHaveBeenCalledOnce()
  rerender(<TripForm {...props} resultGeneration={1} />)
  expect(button).toHaveAttribute('data-state', 'success')
})
