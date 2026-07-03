<script setup lang="ts">
import { ref, nextTick } from 'vue'
import VChart from 'vue-echarts'
import { api, type QueryResult } from '@/api'
import '@/echarts-setup'

const emit = defineEmits<{ close: [] }>()

interface Msg { role: 'user' | 'ai'; text?: string; result?: QueryResult }
const thread = ref<Msg[]>([])
const input = ref('')
const busy = ref(false)
const err = ref('')
const threadEl = ref<HTMLElement | null>(null)

const samples = [
  '各承运商延误率排名',
  '每个工厂的订单量和水位利用率',
  '统计每种服务层级的订单数量',
  '平均运输时效是多少',
]

function buildDynamicOption(r: QueryResult): any {
  // 前端动态直渲：根据后端返回的 chart_type 与数据构建 ECharts option
  const cols = r.columns
  if (r.chart_type === 'table' || cols.length < 2) return null
  const cats = r.rows.map(row => String(row[0]))
  const vals = r.rows.map(row => Number(row[1]))
  const seriesName = cols[1]
  if (r.chart_type === 'pie') {
    return {
      tooltip: { trigger: 'item' },
      legend: { bottom: 0, icon: 'circle', textStyle: { fontSize: 11 } },
      series: [{
        type: 'pie', radius: ['40%', '68%'], center: ['50%', '45%'],
        data: r.rows.map(row => ({ name: String(row[0]), value: Number(row[1]) })),
        itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
        label: { formatter: '{b}\n{d}%', fontSize: 11 },
      }],
      color: ['#0ea5e9', '#8b5cf6', '#f59e0b', '#10b981', '#ef4444'],
    }
  }
  return {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: 50, right: 24, top: 24, bottom: 32 },
    xAxis: { type: 'category', data: cats, axisLabel: { color: '#6b7280' } },
    yAxis: { type: 'value', axisLabel: { color: '#6b7280' }, splitLine: { lineStyle: { color: '#eef2f7' } } },
    series: [{ name: seriesName, type: 'bar', data: vals, barWidth: '46%',
      itemStyle: { color: '#0ea5e9', borderRadius: [6, 6, 0, 0] },
      label: { show: true, position: 'top', color: '#374151', fontWeight: 'bold', fontSize: 10 } }],
  }
}

async function ask(q?: string) {
  const question = (q ?? input.value).trim()
  if (!question || busy.value) return
  input.value = ''
  busy.value = true
  err.value = ''
  thread.value.push({ role: 'user', text: question })
  await nextTick()
  threadEl.value?.scrollTo({ top: threadEl.value.scrollHeight, behavior: 'smooth' })
  try {
    const result = await api.query(question)
    thread.value.push({ role: 'ai', result })
    await nextTick()
    threadEl.value?.scrollTo({ top: threadEl.value.scrollHeight, behavior: 'smooth' })
  } catch (e: any) {
    err.value = e.message || String(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="chat-overlay">
    <div class="chat-overlay-hd">
      <h3><span class="dot-badge"></span> 智能问答 · Text-to-SQL</h3>
      <button class="close" @click="emit('close')">✕</button>
    </div>
    <div class="chat-main">
      <div class="chat-thread" ref="threadEl">
        <div v-if="!thread.length" class="empty" style="padding:30px 10px">
          用自然语言查询供应链数据<br />例如「各承运商延误率排名」
        </div>
        <div v-for="(m, i) in thread" :key="i" :class="['msg', m.role]">
          <div class="who">{{ m.role === 'user' ? '你' : '⚡ 智能问答' }}</div>
          <div class="bubble" v-if="m.role === 'user'">{{ m.text }}</div>
          <div class="bubble" v-else-if="m.result">
            <div v-if="m.result.error" class="result-meta"><span class="err">✗ {{ m.result.error }}</span></div>
            <template v-else>
              <div class="sql-block">{{ m.result.sql }}</div>
              <div class="result-meta">
                <span class="ok">✓ 执行成功</span><span>返回 {{ m.result.row_count }} 行</span>
                <span>建议图：{{ m.result.chart_type }}</span>
              </div>
              <!-- 表格（数据少或无图型时） -->
              <table v-if="m.result.chart_type === 'table' || !buildDynamicOption(m.result)" class="result-table">
                <thead><tr><th v-for="c in m.result.columns" :key="c">{{ c }}</th></tr></thead>
                <tbody>
                  <tr v-for="(row, ri) in m.result.rows.slice(0, 20)" :key="ri">
                    <td v-for="(cell, ci) in row" :key="ci">{{ cell }}</td>
                  </tr>
                </tbody>
              </table>
              <!-- 动态图表（前端直渲） -->
              <div v-else style="height:200px;margin-top:6px">
                <VChart :option="buildDynamicOption(m.result)!" autoresize />
              </div>
              <div class="conclusion"><b>💡 结论：</b>{{ m.result.conclusion }}</div>
            </template>
          </div>
        </div>
      </div>
      <div v-if="err" style="padding:6px 16px;color:var(--red);font-size:12px">⚠ {{ err }}</div>
      <div class="chat-input">
        <div class="samples">
          <span v-for="s in samples" :key="s" class="sample" @click="ask(s)">{{ s }}</span>
        </div>
        <div class="input-row">
          <input v-model="input" placeholder="用自然语言提问…" @keyup.enter="ask()" :disabled="busy" />
          <button class="send" @click="ask()" :disabled="busy || !input.trim()">{{ busy ? '…' : '发送' }}</button>
        </div>
      </div>
    </div>
  </div>
</template>
