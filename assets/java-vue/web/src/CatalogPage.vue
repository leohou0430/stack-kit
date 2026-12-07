<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { searchExhibits, type Exhibit } from './api'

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

onMounted(search)
onUnmounted(() => request?.abort())
</script>

<template>
  <main>
    <h1>展品目录</h1>
    <form role="search" @submit.prevent="search">
      <label for="exhibit-query">展品名称</label>
      <input id="exhibit-query" v-model="query" type="search" />
      <button type="submit">搜索</button>
    </form>
    <p v-if="state === 'loading'" role="status">正在查询</p>
    <p v-else-if="state === 'error'" role="alert">加载失败，请重试。</p>
    <p v-else-if="items.length === 0" role="status">没有匹配的展品。</p>
    <ul v-else>
      <li v-for="item in items" :key="item.id">{{ item.title }}</li>
    </ul>
  </main>
</template>
