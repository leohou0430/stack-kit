<script setup lang="ts">
import { onMounted } from 'vue'
import { useCatalog } from './useCatalog'

const { query, items, state, search } = useCatalog()
onMounted(search)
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
