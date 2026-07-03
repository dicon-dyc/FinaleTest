<script setup lang="ts">
import { ref, watch, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { api, type ShapData, type DecisionData } from '@/api'
import ChartCard from '@/components/ChartCard.vue'

const route = useRoute()
const shap = ref<ShapData | null>(null)
const attribution = ref<string>('')
const decision = ref<DecisionData | null>(null)
const decisionNarrative = ref<string>('')
const loading = ref(true)
const attrLoading = ref(false)
const err = ref('')

function getFilters(): Record<string, string> {
  const f: Record<string, string> = {}
  for (const k of ['origin_port', 'carrier', 'plant'] as const) {
    const v = route.query[k]
    if (typeof v === 'string' && v) f[k] = v
  }
  return f
}

function activeFilterText(): string {
  const f = getFilters()
  const parts: string[] = []
  if (f.origin_port) parts.push(`港口 ${f.origin_port}`)
  if (f.carrier) parts.push(`承运商 ${f.carrier}`)
  if (f.plant) parts.push(`工厂 ${f.plant}`)
  return parts.length ? '（当前筛选：' + parts.join(' / ') + '）' : ''
}

async function fetch(filters: Record<string, string>) {
  loading.value = true; err.value = ''
  attribution.value = ''
  decisionNarrative.value = ''
  try {
    // 快：SHAP 全局 + 决策建议（不依赖 LLM），先渲染
    const [s, d] = await Promise.all([api.explainGlobal(filters), api.decisions(filters)])
    shap.value = s
    decision.value = d
  } catch (e: any) {
    err.value = e.message || String(e)
  } finally {
    loading.value = false
    await nextTick()
  }

  // 慢：大模型归因叙事（基于真实动态业务事实），失败不阻塞
  if (!shap.value?.insufficient) {
    attrLoading.value = true
    api.explainAttribution(filters)
      .then(r => { attribution.value = r.narrative || '（大模型未返回归因叙事）' })
      .catch(e => { attribution.value = `（归因叙事生成失败：${e.message || e}）` })
      .finally(() => { attrLoading.value = false })
    api.decisionNarrative(filters)
      .then(r => { decisionNarrative.value = r.narrative || '' })
      .catch(() => { /* 决策叙事失败静默 */ })
  }
}

fetch(getFilters())
watch(() => route.query, () => fetch(getFilters()), { deep: true })

const priority = (util: number) => util >= 500 ? 'P0' : util >= 200 ? 'P1' : 'P2'
const pillClass = (util: number) => util >= 500 ? 'red' : util >= 200 ? 'amber' : 'green'
</script>

<template>
  <div v-if="loading" class="loading">训练模型 + 计算 SHAP 中…（首次稍慢）</div>
  <div v-else-if="err" class="empty" style="color:var(--red)">后端连接失败：{{ err }}</div>

  <div v-else>
    <div v-if="activeFilterText()" class="filter-banner">📊 已对解析与决策模块应用筛选 {{ activeFilterText() }}</div>

    <!-- 样本不足降级提示 -->
    <div v-if="shap?.insufficient" class="card" style="border-color:var(--amber,#f59e0b)">
      <div class="bd">
        <h3 style="color:var(--amber,#f59e0b)">⚠️ 当前筛选范围样本不足</h3>
        <p style="color:#aebfd2">{{ shap.narrative }}</p>
      </div>
    </div>

    <template v-else>
    <div class="explain-grid">
      <div class="card">
        <div class="hd">
          <h3>SHAP 全局特征重要性 <span class="tag">LightGBM · 延误预测</span></h3>
          <div class="acts">Ship_Status=Late</div>
        </div>
        <div class="bd">
          <ChartCard :option="shap!.option" height="400px" />
          <div class="legend">
            <span><i style="background:var(--primary)"></i>正向贡献（推高延误概率）</span>
            <span style="color:var(--muted)">准确率 {{ shap!.model_accuracy }} · 样本 {{ shap!.sample_size }} · 延误率 {{ shap!.late_rate }}%</span>
          </div>
        </div>
      </div>
      <div class="attr-card">
        <span class="tag">🤖 大模型归因结论</span>
        <h3>延误根因分析</h3>
        <div v-if="attrLoading" class="attr-loading">大模型基于 SHAP 排名与实时业务事实生成归因中…</div>
        <template v-else>
          <p class="attr-text">{{ attribution }}</p>
          <p class="attr-foot">
            归因基于 SHAP 排名（首位 <b>{{ shap!.features[0]?.feature }}</b>，SHAP={{ shap!.features[0]?.value }}）
            与当前筛选下的真实业务事实动态生成，非固定文案。
          </p>
        </template>
      </div>
    </div>
    </template>

    <div class="decision-card">
      <div class="hd">
        <h3>🚨 改道分流智能决策 <span class="tag">WhCapacities + ProductsPerPlant + PlantPorts</span></h3>
        <div class="acts">水位利用率 ≥ {{ decision!.threshold }}% 视为爆仓</div>
      </div>

      <div v-if="!decision!.decisions.length" class="empty">
        当前筛选条件下无爆仓工厂（所有工厂水位均低于 {{ decision!.threshold }}%），无需分流。
      </div>

      <div v-for="(dec, idx) in decision!.decisions" :key="idx" class="reroute-block">
        <div class="reroute-flow">
          <div class="node src">
            <div class="mt">爆仓源工厂</div>
            <div class="nm">{{ dec.source.plant }}</div>
            <div class="big">{{ dec.source.utilization }}%</div>
            <div class="mt">订单 {{ dec.source.orders }} / 容量 {{ dec.source.capacity }}</div>
          </div>
          <div class="arrow">→</div>
          <div v-for="t in dec.targets" :key="t.plant" class="node tgt">
            <div class="mt">推荐 → {{ t.plant }}<span v-if="t.same_product"> ·同产品</span><span v-if="t.same_port"> ·同港口</span></div>
            <div class="nm">空闲 {{ t.spare_capacity }}</div>
            <div class="big">{{ t.utilization }}%</div>
            <div class="mt">{{ t.cost_impact }}</div>
          </div>
        </div>
        <table class="dec-table">
          <thead><tr><th>目标工厂</th><th>空闲产能</th><th>当前水位</th><th>同产品</th><th>同港口</th><th>成本影响</th><th>优先级</th></tr></thead>
          <tbody>
            <tr v-for="t in dec.targets" :key="t.plant">
              <td><b>{{ t.plant }}</b></td>
              <td>{{ t.spare_capacity }}</td>
              <td>{{ t.utilization }}%</td>
              <td><span :class="['pill', t.same_product ? 'green' : 'amber']">{{ t.same_product ? '是' : '否' }}</span></td>
              <td><span :class="['pill', t.same_port ? 'green' : 'amber']">{{ t.same_port ? '是' : '否' }}</span></td>
              <td>{{ t.cost_impact }}</td>
              <td><span :class="['pill', pillClass(dec.source.utilization)]">{{ priority(dec.source.utilization) }}</span></td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="ribbon" v-if="decisionNarrative">💡 <b>大模型决策叙事：</b>{{ decisionNarrative }}</div>
    </div>
  </div>
</template>
