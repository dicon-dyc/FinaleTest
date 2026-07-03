<script setup lang="ts">
import { ref, watch, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { api, type DashboardAll } from '@/api'
import ChartCard from '@/components/ChartCard.vue'

const route = useRoute()
const data = ref<DashboardAll | null>(null)
const loading = ref(true)
const err = ref('')

async function fetch(filters: Record<string,string>) {
  loading.value = true; err.value = ''
  try {
    data.value = await api.dashboard(filters)
  } catch (e: any) {
    err.value = e.message || String(e)
  } finally {
    loading.value = false
    await nextTick()
  }
}

function getFilters(): Record<string,string> {
  const f: Record<string,string> = {}
  for (const k of ['origin_port','carrier','plant'] as const) {
    const v = route.query[k]
    if (typeof v === 'string' && v) f[k] = v
  }
  return f
}

fetch(getFilters())
watch(() => route.query, () => fetch(getFilters()), { deep: true })
</script>

<template>
  <div v-if="loading" class="loading">加载看板数据…</div>
  <div v-else-if="err" class="empty" style="color:var(--red)">后端连接失败：{{ err }}<br />请确认后端已启动 (uvicorn，端口 8000)</div>

  <div v-else-if="data">
    <!-- KPI -->
    <div class="grid kpi-row">
      <div class="card kpi"><div class="bd">
        <div class="lbl">总订单量</div>
        <div class="val">{{ data.kpi.total_orders.toLocaleString() }}</div>
        <div class="delta up">▲ AI 增强后突破 1 万行</div>
      </div><div class="ico b">📦</div></div>
      <div class="card kpi"><div class="bd">
        <div class="lbl">准时率 OTIF</div>
        <div class="val">{{ data.kpi.otif }}<span style="font-size:16px">%</span></div>
        <div class="delta down">▼ 延误 {{ data.kpi.late }} 单待治理</div>
      </div><div class="ico a">⏰</div></div>
      <div class="card kpi"><div class="bd">
        <div class="lbl">平均运输时效</div>
        <div class="val">{{ data.kpi.avg_transit_days }}<span style="font-size:16px">天</span></div>
        <div class="delta flat">— 区间 0 ~ 4 天</div>
      </div><div class="ico g">📈</div></div>
      <div class="card kpi"><div class="bd">
        <div class="lbl">估算总成本</div>
        <div class="val">¥{{ data.kpi.total_cost_m }}<span style="font-size:16px">M</span></div>
        <div class="delta up">▲ 仓储 ¥{{ data.kpi.wh_cost_m }}M + 运费 ¥{{ data.kpi.freight_cost_m }}M</div>
      </div><div class="ico p">💰</div></div>
    </div>

    <div class="grid row-2">
      <div class="card">
        <div class="hd"><h3>港口吞吐量 <span class="tag">按始发港</span></h3><div class="acts">单位：订单数</div></div>
        <div class="bd"><ChartCard :option="data.port_throughput.option" />
          <div class="legend"><span v-for="d in data.port_throughput.data" :key="d.port"><i :style="{background:'#0ea5e9'}"></i>{{ d.port }} — {{ d.orders.toLocaleString() }} ({{ d.ratio }}%)</span></div>
        </div>
      </div>
      <div class="card">
        <div class="hd"><h3>履约状态分布 <span class="tag">OTIF</span></h3></div>
        <div class="bd"><ChartCard :option="data.status.option" height="240px" /></div>
      </div>
    </div>

    <div class="grid row-2b">
      <div class="card">
        <div class="hd"><h3>承运商绩效 <span class="tag">运量 × 延误率</span></h3></div>
        <div class="bd"><ChartCard :option="data.carrier.option" /></div>
      </div>
      <div class="card">
        <div class="hd"><h3 style="color:var(--red)">仓库水位监控 <span class="tag" style="background:#fee2e2;color:var(--red)">{{ data.plant.overload_count }} 处超载</span></h3><div class="acts">vs Daily Capacity</div></div>
        <div class="bd"><ChartCard :option="data.plant.option" height="320px" /></div>
      </div>
    </div>

    <div class="grid row-2">
      <div class="card">
        <div class="hd"><h3>运输时效分布 <span class="tag">Transit_Days</span></h3></div>
        <div class="bd"><ChartCard :option="data.transit.option" height="240px" /></div>
      </div>
      <div class="card">
        <div class="hd"><h3>服务层级分布 <span class="tag">Service_Level</span></h3></div>
        <div class="bd"><ChartCard :option="data.service.option" height="240px" /></div>
      </div>
    </div>
  </div>
</template>
