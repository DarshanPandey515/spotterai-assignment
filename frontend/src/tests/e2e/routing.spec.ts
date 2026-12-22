import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'
import type { TripResponse } from '../../api/types'
import { capabilities, corridor, trip } from '../fixtures/api'

const mapTrip: TripResponse = {
  ...trip,
  routes: trip.routes.map((route, i) => ({
    ...route,
    geometry: {
      type: 'LineString',
      coordinates: [
        [-100, 40],
        [-99, 41 - i],
        [-97, 41 - i],
        [-96, 40],
      ],
    },
    checkpoints: [],
  })),
}

const denseCorridor = {
  ...corridor,
  points: Array.from({ length: 300 }, (_, id) => ({
    id,
    location: [-100 + (id % 100) * 0.04, 39 + Math.floor(id / 100)] as [
      number,
      number,
    ],
  })),
  frames: corridor.frames.map((frame) => ({
    ...frame,
    risks: Array.from({ length: 300 }, (_, index) =>
      index % 10 === 0 ? null : frame.hour < 24 ? 'low' : 'high',
    ),
  })),
}

async function submitTrip(page: Page) {
  await page.route('**/health/', (route) =>
    route.fulfill({ json: { status: 'ok' } }),
  )
  await page.route('**/api/capabilities/', (route) =>
    route.fulfill({ json: capabilities }),
  )
  await page.route('**/api/trips/', (route) => route.fulfill({ json: mapTrip }))
  await page.route('https://basemaps.cartocdn.com/**', (route) =>
    route.fulfill({
      json: {
        version: 8,
        sources: {},
        layers: [
          {
            id: 'background',
            type: 'background',
            paint: { 'background-color': '#fafafa' },
          },
        ],
      },
      headers: { 'access-control-allow-origin': '*' },
    }),
  )
  await page.goto('/')
  await page.getByLabel('Origin', { exact: true }).fill('Chicago')
  await page.getByLabel('Destination', { exact: true }).fill('Denver')
  await page.getByLabel('Load (lb)', { exact: true }).fill('40000')
  await page.getByRole('button', { name: 'Compare routes' }).click()
  await expect(
    page.getByRole('heading', { name: 'Route comparison' }),
  ).toBeVisible()
  await expect(page.getByText('Loading map…')).toHaveCount(0)
  await expect(
    page.getByText('Map unavailable.', { exact: false }),
  ).toHaveCount(0)
}

test('keyboard slider uses cached frames and retains the map on a narrow screen', async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const calls: string[] = []
  page.on('request', (request) => {
    if (
      !request.url().startsWith('data:') &&
      !request.url().startsWith('blob:')
    )
      calls.push(request.url())
  })
  await page.route('**/api/corridor/', (route) =>
    route.fulfill({ json: denseCorridor }),
  )
  await submitTrip(page)
  const slider = page.getByRole('slider', { name: 'Forecast hour' })
  await expect(slider).toBeEnabled()
  const canvas = page.locator('canvas.maplibregl-canvas')
  await expect(canvas).toBeVisible()
  await canvas.evaluate((node) =>
    node.setAttribute('data-original-canvas', 'true'),
  )
  await slider.focus()
  await slider.press('Home')
  await expect(slider).toHaveValue('0')
  const requestsBefore = calls.length
  await slider.press('ArrowRight')
  await expect(slider).toHaveValue('1')
  await slider.press('End')
  await expect(slider).toHaveValue('48')
  await expect(slider).toHaveAttribute('aria-valuetext', /48 hours.*UTC/)
  await expect(page.getByText(/30 of 300 locations unavailable/)).toBeVisible()
  await slider.evaluate((element) => {
    element.addEventListener(
      'pointerdown',
      () => {
        const frames: number[] = []
        let handle = 0
        const frame = (timestamp: number) => {
          frames.push(timestamp)
          handle = requestAnimationFrame(frame)
        }
        handle = requestAnimationFrame(frame)
        window.addEventListener(
          'pointerup',
          () => {
            cancelAnimationFrame(handle)
            element.dataset.dragFrames = JSON.stringify(frames)
          },
          { once: true },
        )
      },
      { once: true },
    )
  })
  await slider.scrollIntoViewIfNeeded()
  const track = await slider.boundingBox()
  if (!track) throw new Error('Forecast slider bounds not available')
  const y = track.y + track.height / 2
  await page.mouse.move(track.x + track.width - 10, y)
  await page.mouse.down()
  await page.mouse.move(track.x + 10, y, { steps: 48 })
  await page.mouse.up()
  expect(Number(await slider.inputValue())).toBeLessThanOrEqual(4)
  const times: number[] = JSON.parse(
    (await slider.getAttribute('data-drag-frames')) ?? '[]',
  )
  const intervals = times
    .slice(1)
    .map((time, index) => time - times[index])
    .sort((a, b) => a - b)
  await test.info().attach('forecast-drag-frame-pacing', {
    body: JSON.stringify({
      samples: intervals.length,
      medianMs: intervals[Math.floor(intervals.length / 2)],
      maxMs: intervals.at(-1),
    }),
    contentType: 'application/json',
  })
  expect(calls).toHaveLength(requestsBefore)
  await expect(canvas).toHaveAttribute('data-original-canvas', 'true')
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true)
})

test('clicking an alternative line selects it and reuses corridor on return', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1536, height: 746 })
  const lookups: unknown[] = []
  await page.route('**/api/corridor/', (route) => {
    lookups.push(route.request().postDataJSON().geometry.coordinates)
    return route.fulfill({ json: corridor })
  })
  await submitTrip(page)
  const slider = page.getByRole('slider', { name: 'Forecast hour' })
  await expect(slider).toBeEnabled()
  const map = page.getByRole('region', { name: 'Route map' })
  const canvas = map.locator('canvas.maplibregl-canvas')
  await expect(canvas).toBeVisible()
  await canvas.scrollIntoViewIfNeeded()
  const bounds = await canvas.boundingBox()
  if (!bounds) throw new Error('Map bounds not available')
  const middle = { x: bounds.width / 2, y: bounds.height / 2 }
  await expect
    .poll(async () => {
      await page.mouse.move(bounds.x + middle.x + 2, bounds.y + middle.y)
      await page.mouse.move(bounds.x + middle.x, bounds.y + middle.y)
      return canvas.evaluate((node) => node.style.cursor)
    })
    .toBe('pointer')
  await canvas.click({ position: middle })
  const other = page.getByRole('button', { name: /^Route 2\b/ })
  await expect(other).toHaveAttribute('aria-pressed', 'true')
  await expect(slider).toBeEnabled()
  expect(lookups).toEqual(
    mapTrip.routes.slice(0, 2).map((route) => route.geometry.coordinates),
  )

  await page.getByRole('button', { name: /^Route 1\b/ }).click()
  await expect(slider).toBeEnabled()
  expect(lookups).toHaveLength(2)
  await expect(
    page.getByText('Weather-aware routing', { exact: true }),
  ).toHaveCount(0)
  expect(
    await slider.evaluate(
      (element) => element.getBoundingClientRect().bottom <= window.innerHeight,
    ),
  ).toBe(true)
  await page.locator('aside').evaluate((element) => element.scrollTo(0, 0))
  await test.info().attach('desktop-layout', {
    body: await page.screenshot({ fullPage: true }),
    contentType: 'image/png',
  })
})
