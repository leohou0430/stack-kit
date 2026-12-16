import { effectScope } from 'vue'
import { afterEach, expect, it, vi } from 'vitest'
import { useCatalog } from '../src/useCatalog'

afterEach(() => vi.unstubAllGlobals())

it('ignores a late response even when the transport ignores cancellation', async () => {
  const scope = effectScope()
  const catalog = scope.run(useCatalog)!
  const pending: ((response: Response) => void)[] = []
  const signals: AbortSignal[] = []
  vi.stubGlobal('fetch', (_url: string, options: RequestInit) => {
    signals.push(options.signal!)
    return new Promise<Response>((resolve) => pending.push(resolve))
  })
  const oldRequest = catalog.search()
  catalog.query.value = '蓝色'
  const current = catalog.search()
  expect(signals[0].aborted).toBe(true)
  const item = { id: 'blue-cube', title: '蓝色立方体' }
  pending[1](Response.json({ items: [item] }))
  await current
  pending[0](Response.json({ items: [] }))
  await oldRequest
  expect(catalog.items.value).toEqual([item])
  const last = catalog.search()
  scope.stop()
  expect(signals[2].aborted).toBe(true)
  pending[2](Response.json({ items: [] }))
  await last
  expect(catalog.items.value).toEqual([item])
})
