import Ajv2020, { type ValidateFunction } from 'ajv/dist/2020.js'
import specification from '../../api/openapi.json'
import type { Exhibit, ExhibitList } from './generated/api'

export type { Exhibit }

export const CATALOG_TIMEOUT_MS = 5000

const listSchema =
  specification.paths['/api/exhibits'].get.responses['200'].content[
    'application/json'
  ].schema
const ajv = new Ajv2020()
ajv.addKeyword('components')
const validateResponse: ValidateFunction<ExhibitList> = ajv.compile({
  ...listSchema,
  components: specification.components,
})

export function readExhibits(payload: unknown): Exhibit[] {
  if (!validateResponse(payload)) {
    throw new Error('Invalid catalog response')
  }
  return payload.items
}

export async function searchExhibits(
  query: string,
  signal: AbortSignal,
): Promise<Exhibit[]> {
  const controller = new AbortController()
  const forward = () => controller.abort(signal.reason)
  if (signal.aborted) {
    forward()
  } else {
    signal.addEventListener('abort', forward, { once: true })
  }
  const timeout = setTimeout(
    () =>
      controller.abort(
        new DOMException('Catalog request timed out', 'TimeoutError'),
      ),
    CATALOG_TIMEOUT_MS,
  )
  try {
    const params = new URLSearchParams({ q: query })
    const response = await fetch(`/api/exhibits?${params.toString()}`, {
      signal: controller.signal,
    })
    if (!response.ok) {
      throw new Error('Catalog request failed')
    }
    return readExhibits(await response.json())
  } finally {
    clearTimeout(timeout)
    signal.removeEventListener('abort', forward)
  }
}
