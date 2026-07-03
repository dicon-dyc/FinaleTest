<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ChatPanel from '@/components/ChatPanel.vue'
import { api, type FilterOptions } from '@/api'

const route = useRoute()
const router = useRouter()
const chatOpen = ref(false)

const filterOpts = ref<FilterOptions>({ origin_port: [], carrier: [], plant: [] })
const filters = ref({ origin_port: '', carrier: '', plant: '' })

onMounted(async () => {
  try {
    filterOpts.value = await api.filterOptions()
  } catch (_) {}
  // 从 URL query 恢复筛选状态
  for (const k of ['origin_port', 'carrier', 'plant'] as const) {
    const v = route.query[k]
    if (typeof v === 'string') filters.value[k] = v
  }
})

function setFilter(key: string, value: string) {
  filters.value = { ...filters.value, [key]: value }
  // 更新 URL query（触发视图重载）
  const q: Record<string,string> = {}
  for (const k of ['origin_port', 'carrier', 'plant'] as const) {
    if (filters.value[k]) q[k] = filters.value[k]
  }
  router.replace({ query: q })
}

const labels: Record<string,string> = { origin_port: '港口', carrier: '承运商', plant: '工厂' }
</script>

<template>
  <div class="app-shell">
    <aside class="sidebar">
      <div class="brand">
        <div class="mark">SL</div>
        <div class="txt">
          <h1>供应链物流<br />智能分析平台</h1>
        </div>
      </div>
      <nav class="nav">
        <div class="nav-group">分析模块</div>
        <router-link to="/dashboard" class="nav-item" :class="{ active: route.name === 'dashboard' }">
          <svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="9" rx="1"/><rect x="14" y="3" width="7" height="5" rx="1"/><rect x="14" y="12" width="7" height="9" rx="1"/><rect x="3" y="16" width="7" height="5" rx="1"/></svg>
          BI 数据看板
        </router-link>
        <router-link to="/explain" class="nav-item" :class="{ active: route.name === 'explain' }">
          <svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="3"/><path d="M12 1v6m0 10v6m11-11h-6M7 12H1m17.07-7.07l-4.24 4.24M9.17 14.83l-4.24 4.24m0-14.14l4.24 4.24m5.66 5.66l4.24 4.24"/></svg>
          解释与决策 (SHAP)
        </router-link>
      </nav>
    </aside>

    <main class="main">
      <div class="topbar">
        <div class="crumb">
          <span class="ttl">{{ route.meta.title || 'BI 数据看板' }}</span>
          <span class="sub">{{ route.meta.sub }}</span>
        </div>
        <div class="filters">
          <div v-for="key in (['origin_port','carrier','plant'] as const)" :key="key" class="filter-chip" style="position:relative">
            <span class="k">{{ labels[key] }}</span>
            <select class="filter-sel" :value="filters[key]" @change="setFilter(key, ($event.target as HTMLSelectElement).value)">
              <option value="">全部</option>
              <option v-for="opt in filterOpts[key]" :key="opt" :value="opt">{{ opt }}</option>
            </select>
          </div>
        </div>
      </div>
      <div class="content">
        <router-view :key="$route.fullPath" />
      </div>
    </main>

    <button class="chat-fab" title="智能问答 · Text-to-SQL" @click="chatOpen = !chatOpen">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="22" height="22"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/></svg>
    </button>
    <ChatPanel v-if="chatOpen" @close="chatOpen = false" />
  </div>
</template>

<style>
.filter-sel {
  appearance: none; -webkit-appearance: none;
  border: none; background: transparent;
  font-size: 12px; font-weight: 600; color: var(--text);
  outline: none; cursor: pointer; padding-right: 14px;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='8' height='5'%3E%3Cpath d='M0 0l4 5 4-5z' fill='%236b7280'/%3E%3C/svg%3E");
  background-repeat: no-repeat; background-position: right center;
}
</style>
