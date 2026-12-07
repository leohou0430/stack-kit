import { describe, expect, it } from 'vitest'
import { readExhibits } from '../src/api'

describe('readExhibits', () => {
  it('keeps an empty result distinct from an invalid response', () => {
    expect(readExhibits({ items: [] })).toEqual([])
    expect(() => readExhibits({ items: [{ id: 1, title: '展品' }] })).toThrow(
      'Invalid catalog response',
    )
  })
})
