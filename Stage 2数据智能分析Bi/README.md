# 阶段二系统实现（后端 + 前端）

基于 [设计文档](design/需求分析.md) 与 [HTML 原型](design/prototype/index.html) 的完整实现。
对应评分：细则 4（BI + 大模型融合）+ 细则 5（SHAP 解释 + 改道分流）。

## 目录结构

```
design/       需求分析 + HTML 高保真原型
backend/      FastAPI + pyecharts + 多 LLM 中转层 + SQLite
frontend/     Vue 3 + Vite + TS + vue-echarts
```

## 技术栈对应

| 选项 | 实现 |
|------|------|
| 后端 | FastAPI（REST）+ SQLite（复用 Stage 1 的 data.db） |
| 前端 | Vue 3 + Vite + TypeScript |
| 静态图表（看板） | pyecharts 后端生成 option JSON → 前端 vue-echarts 渲染 |
| 动态图表（Text-to-SQL 结果） | 前端 ECharts 直渲（按返回的 chart_type 自选图） |
| LLM 中转层 | 抽象 `LLMClient`，支持 Anthropic / Qwen / DeepSeek 三种格式，url+key 写配置文件 |

---

## 一、后端启动

```bash
cd backend
pip install -r requirements.txt

# 配置 LLM 中转站（必填 Text-to-SQL / 归因叙事）
cp config.example.yaml config.yaml
# 编辑 config.yaml：填入 provider / base_url / api_key / model
#   - provider: anthropic | qwen | deepseek（决定请求/响应适配器）
#   - base_url: 你的中转站地址
#   - api_key / model

python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
# 接口文档：http://127.0.0.1:8000/docs
```

> 若 LLM 中转站未配置，看板（FR1）与 SHAP+决策（FR3/FR4）仍可正常使用；
> 仅 Text-to-SQL（FR2）与大模型叙事会返回"请配置 LLM"的结构化提示。

### 关键路由

| 方法 | 路径 | 说明 | 对应 FR |
|------|------|------|---------|
| GET | `/api/dashboard/all` | 看板全部数据 + pyecharts option | FR1 |
| GET | `/api/dashboard/kpi` | 四项 KPI | FR1 |
| GET | `/api/dashboard/{port_throughput,status,carrier,plant,transit,service}` | 各分项 | FR1 |
| POST | `/api/query` | 自然语言 → SQL → 结果 → 结论 | FR2 |
| GET | `/api/explain/global` | SHAP 全局特征重要性 | FR3 |
| GET | `/api/explain/attribution` | SHAP + 大模型归因叙事 | FR3 |
| GET | `/api/decision/reroute` | 改道分流建议（爆仓识别+候选） | FR4 |
| GET | `/api/decision/narrative` | 分流建议 + 大模型叙事 | FR4 |

### 后端模块

```
app/
├── main.py              FastAPI 入口 + CORS + 路由挂载
├── config.py            读取 config.yaml（url/key 不硬编码）
├── database.py          SQLite 连接 + 受控 SELECT 执行器（仅允许只读）
├── llm/                 LLM 中转抽象层
│   ├── base.py          LLMClient 抽象 + 统一 chat() 接口
│   ├── anthropic_client.py   Anthropic Messages 格式（默认）
│   ├── qwen_client.py        Qwen / OpenAI 兼容格式
│   ├── deepseek_client.py    DeepSeek 格式（双路径兼容）
│   └── factory.py       按 config.provider 路由
├── charts/builder.py    pyecharts 静态图构建器（7 种图）
├── services/            业务逻辑
│   ├── dashboard_service.py   FR1 看板聚合查询
│   ├── query_service.py       FR2 Text-to-SQL（Schema 注入 + 受控执行 + 选图 + 结论）
│   ├── explain_service.py     FR3 LightGBM + SHAP + 归因叙事
│   └── decision_service.py    FR4 爆仓识别 + 分流推荐（WhCapacities/ProductsPerPlant/PlantPorts）
└── routers/             REST 路由
```

---

## 二、前端启动

```bash
cd frontend
npm install
npm run dev
# 打开 http://localhost:5173
```

Vite 已配置代理：`/api/* → http://127.0.0.1:8000`，需后端先启动。

### 前端模块

```
src/
├── App.vue              根布局：缩窄侧边栏 + 顶栏筛选 + 浮动问答 FAB
├── views/
│   ├── DashboardView.vue   FR1 看板（渲染 pyecharts option）
│   └── ExplainView.vue     FR3 SHAP + FR4 改道分流决策卡
├── components/
│   ├── ChatPanel.vue    FR2 浮动 Text-to-SQL（动态图前端直渲）
│   └── ChartCard.vue    vue-echarts 封装
├── api/index.ts         axios 封装 + TS 类型
├── echarts-setup.ts     ECharts 按需注册
└── styles.css           全局样式（移植自原型）
```

构建生产包：`npm run build`，产物在 `frontend/dist/`。

---

## 三、功能与评分细则对应

| 细则 | 功能 | 验证方式 |
|------|------|----------|
| 细则 4 | BI 看板（港口吞吐/承运商绩效/仓库水位/时效/服务层级/状态） | 访问看板页，6 类图表联动真实 data.db 数据 |
| 细则 4 | Text-to-SQL 自然语言查询 | 点右下角 FAB，提问"各承运商延误率排名"→ 看 SQL+图表+结论 |
| 细则 5 | 变量探索 + SHAP 解释 | 切到"解释与决策"页，看 SHAP 特征重要性（真实 LightGBM 训练） |
| 细则 5 | 结合 WhCapacities 改道分流 | 决策卡显示爆仓工厂（PLANT03 1183%）→ 推荐分流目标 + 成本影响 |

---

## 四、已识别数据风险（实现中的处理）

| 风险 | 处理 |
|------|------|
| Order_Date 单日塌缩 | 看板弱化时间序列，改为分布/绩效视角 |
| 港口极度不均衡 | 港口吞吐图 + Route 视角提示 |
| 容量单位致水位 >1000% | 水位图以"相对水位"呈现，红色标超载、阈值线标 100% |

---

## 五、LLM 中转配置说明

`config.yaml` 的 `llm` 段决定 Text-to-SQL 与叙事用哪个中转站：

```yaml
llm:
  provider: anthropic      # 请求/响应适配器：anthropic | qwen | deepseek
  base_url: "https://your-relay-station.example.com"
  api_key: "sk-xxx"
  model: "claude-sonnet-4-6"
```

- **Anthropic 格式**（默认）：`POST {base_url}/v1/messages`，header `x-api-key` + `anthropic-version`。
- **Qwen 格式**：`POST {base_url}/v1/chat/completions`，`Authorization: Bearer`。
- **DeepSeek 格式**：自动兼容 `{base_url}/chat/completions` 与 `{base_url}/v1/chat/completions` 两种路径。

切换 provider 只需改配置文件，无需改代码（`llm/factory.py` 自动路由）。
