import axios from 'axios'

const http = axios.create({ baseURL: '/api', timeout: 90_000 })

export interface KpiData {
  total_orders: number; otif: number; late: number; avg_transit_days: number
  total_cost_m: number; wh_cost_m: number; freight_cost_m: number
}
export interface ChartPayload { data: any[]; option: any }
export interface PlantPayload extends ChartPayload { overload_count: number }
export interface DashboardAll {
  kpi: KpiData
  port_throughput: ChartPayload
  status: ChartPayload
  carrier: ChartPayload
  plant: PlantPayload
  transit: ChartPayload
  service: ChartPayload
}
export interface QueryResult {
  question: string; sql: string; executed: boolean
  columns: string[]; rows: any[][]; row_count: number
  chart_type: string; conclusion: string; error: string | null
}
export interface ShapData {
  features: { feature: string; value: number }[]
  option: any; model_accuracy: number; sample_size: number; late_rate: number
  narrative?: string; insufficient?: boolean
}
export interface DecisionData {
  overloads: any[]; decisions: any[]; threshold: number; narrative?: string
}

export interface FilterOptions { origin_port: string[]; carrier: string[]; plant: string[] }

function qs(filters?: Record<string,string>): string {
  if (!filters) return ''
  const params = new URLSearchParams()
  Object.entries(filters).forEach(([k,v]) => { if(v) params.set(k,v) })
  const s = params.toString()
  return s ? '?'+s : ''
}

export const api = {
  dashboard: (filters?: Record<string,string>) =>
    http.get<DashboardAll>('/dashboard/all' + qs(filters)).then(r => r.data),
  filterOptions: () => http.get<FilterOptions>('/dashboard/filter-options').then(r => r.data),
  query: (question: string) => http.post<QueryResult>('/query', { question }).then(r => r.data),
  explainGlobal: (filters?: Record<string,string>) =>
    http.get<ShapData>('/explain/global' + qs(filters)).then(r => r.data),
  explainAttribution: (filters?: Record<string,string>) =>
    http.get<ShapData>('/explain/attribution' + qs(filters)).then(r => r.data),
  decisions: (filters?: Record<string,string>) =>
    http.get<DecisionData>('/decision/reroute' + qs(filters)).then(r => r.data),
  decisionNarrative: (filters?: Record<string,string>) =>
    http.get<DecisionData>('/decision/narrative' + qs(filters)).then(r => r.data),
}
