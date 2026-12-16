import { onScopeDispose, ref } from 'vue'
import { searchExhibits, type Exhibit } from './api'

export function useCatalog() {
  const query = ref('')
  const items = ref<Exhibit[]>([])
  const state = ref<'loading' | 'ready' | 'error'>('loading')
  let request: AbortController | undefined

  async function search() {
    request?.abort()
    const current = new AbortController()
    request = current
    state.value = 'loading'
    try {
      const result = await searchExhibits(query.value, current.signal)
      if (request === current) {
        items.value = result
        state.value = 'ready'
      }
    } catch {
      if (request === current && !current.signal.aborted) {
        state.value = 'error'
      }
    }
  }

  onScopeDispose(() => {
    request?.abort()
    request = undefined
  })
  return { query, items, state, search }
}
