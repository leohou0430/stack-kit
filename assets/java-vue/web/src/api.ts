export interface Exhibit {
  id: string
  title: string
}

function isExhibit(value: unknown): value is Exhibit {
  return (
    typeof value === 'object' &&
    value !== null &&
    'id' in value &&
    typeof value.id === 'string' &&
    'title' in value &&
    typeof value.title === 'string'
  )
}

export function readExhibits(payload: unknown): Exhibit[] {
  if (
    typeof payload !== 'object' ||
    payload === null ||
    !('items' in payload) ||
    !Array.isArray(payload.items) ||
    !payload.items.every(isExhibit)
  ) {
    throw new Error('Invalid catalog response')
  }
  return payload.items
}

export async function searchExhibits(
  query: string,
  signal: AbortSignal,
): Promise<Exhibit[]> {
  const params = new URLSearchParams({ q: query })
  const response = await fetch('/api/exhibits?' + params, { signal })
  if (!response.ok) {
    throw new Error('Catalog request failed')
  }
  return readExhibits(await response.json())
}
