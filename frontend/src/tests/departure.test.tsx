import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import { TripForm } from '../features/trip/TripForm'
import { capabilities } from './fixtures/api'

it('combines an EasyUI calendar selection and time into the correct ISO departure', async () => {
  const onSubmit = vi.fn()
  render(
    <TripForm
      capabilities={capabilities}
      blocked={false}
      pending={false}
      error={null}
      onSubmit={onSubmit}
    />,
  )
  fireEvent.change(screen.getByLabelText('Origin'), {
    target: { value: 'Chicago' },
  })
  fireEvent.change(screen.getByLabelText('Destination'), {
    target: { value: 'Denver' },
  })
  fireEvent.change(screen.getByLabelText('Load (lb)'), {
    target: { value: '40000' },
  })
  const tomorrow = new Date()
  tomorrow.setDate(tomorrow.getDate() + 1)
  tomorrow.setHours(14, 45, 0, 0)
  const trigger = screen.getByRole('button', { name: 'Departure date' })
  fireEvent.click(trigger)
  expect(
    screen.getByRole('dialog', { name: 'Choose date' }),
  ).toBeInTheDocument()
  const label = new Intl.DateTimeFormat(undefined, {
    dateStyle: 'full',
  }).format(tomorrow)
  if (tomorrow.getMonth() !== new Date(Date.now() + 3600000).getMonth())
    fireEvent.click(screen.getByRole('button', { name: 'Next month' }))
  fireEvent.click(await screen.findByRole('button', { name: label }))
  await waitFor(() => expect(trigger).toHaveAttribute('aria-expanded', 'false'))
  fireEvent.change(screen.getByLabelText('Departure time'), {
    target: { value: '14:45' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Compare routes' }))
  expect(onSubmit).toHaveBeenCalledOnce()
  expect(onSubmit.mock.calls[0][0].departure_at).toBe(tomorrow.toISOString())
})

it('closes the calendar with Escape and rejects a cleared departure time', async () => {
  const onSubmit = vi.fn()
  render(
    <TripForm
      capabilities={capabilities}
      blocked={false}
      pending={false}
      error={null}
      onSubmit={onSubmit}
    />,
  )
  const trigger = screen.getByRole('button', { name: 'Departure date' })
  fireEvent.click(trigger)
  fireEvent.keyDown(document, { key: 'Escape' })
  await waitFor(() => expect(trigger).toHaveAttribute('aria-expanded', 'false'))
  expect(trigger).toHaveFocus()
  fireEvent.change(screen.getByLabelText('Departure time'), {
    target: { value: '' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Compare routes' }))
  expect(
    screen.getByText('Enter a departure date and time.'),
  ).toBeInTheDocument()
  expect(onSubmit).not.toHaveBeenCalled()
})
