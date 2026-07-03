import { createRouter, createWebHashHistory } from 'vue-router'

const routes = [
  { path: '/', redirect: '/dashboard' },
  { path: '/dashboard', name: 'dashboard', component: () => import('@/views/DashboardView.vue'), meta: { title: 'BI 数据看板', sub: '· 港口吞吐 / 承运商绩效 / 仓库水位' } },
  { path: '/explain', name: 'explain', component: () => import('@/views/ExplainView.vue'), meta: { title: '解释与决策 · SHAP', sub: '· 延误归因 + 改道分流' } },
]

const router = createRouter({ history: createWebHashHistory(), routes })
export default router
