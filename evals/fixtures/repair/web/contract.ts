// Synthetic repair fixture: the guard accepts any array without checking items.
export function readExhibits(payload: unknown): unknown[] {
  if (
    typeof payload !== 'object' ||
    payload === null ||
    !('items' in payload) ||
    !Array.isArray(payload.items)
  ) {
    throw new Error('Invalid catalog response')
  }
  return payload.items
}
