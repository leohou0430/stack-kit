import { afterEach, describe, expect, it, vi } from 'vitest'
import { CATALOG_TIMEOUT_MS, readExhibits, searchExhibits } from '../src/api'

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('readExhibits', () => {
  it('keeps an empty result distinct from an invalid response', () => {
    expect(readExhibits({ items: [] })).toEqual([])
    expect(() => readExhibits({ items: [{ id: 1, title: '展品' }] })).toThrow(
      'Invalid catalog response',
    )
  })
})

describe('searchExhibits', () => {
  it('reports a failed response and an invalid body', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(new Response('{}', { status: 500 })),
    )
    await expect(
      searchExhibits('蓝色', new AbortController().signal),
    ).rejects.toThrow('Catalog request failed')
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(Response.json({ items: 'wrong' })),
    )
    await expect(
      searchExhibits('蓝色', new AbortController().signal),
    ).rejects.toThrow('Invalid catalog response')
  })

  it('aborts a hanging request after the timeout', async () => {
    vi.useFakeTimers()
    const signals: AbortSignal[] = []
    vi.stubGlobal('fetch', (_url: string, options: RequestInit) => {
      const signal = options.signal!
      signals.push(signal)
      return new Promise<Response>((_resolve, reject) => {
        signal.addEventListener(
          'abort',
          () => reject(new Error(String(signal.reason))),
          {
            once: true,
          },
        )
      })
    })
    const pending = searchExhibits('蓝色', new AbortController().signal)
    const failure = expect(pending).rejects.toThrow('Catalog request timed out')
    await vi.advanceTimersByTimeAsync(CATALOG_TIMEOUT_MS)
    await failure
    expect(signals[0].aborted).toBe(true)
  })
})
