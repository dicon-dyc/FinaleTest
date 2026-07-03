"""Text-to-SQL 服务（对应 FR2 / 细则 4）。

链路：自然语言 → (Schema注入Prompt) → LLM生成SQL → 受控SELECT执行 → 自动选图 → 大模型生成结论。
"""
from __future__ import annotations

import re
from typing import Any

from ..database import run_select
from ..llm import get_llm_client

# 7 张表的 DDL + 字段注释，注入 Prompt 保证 LLM 知道 schema
SCHEMA_DOC = """
数据库为 SQLite，包含以下 7 张表：

1. Processed_OrderList（订单事实表，12928 行）
   - Order_ID (INT, 主键): 订单编号
   - Order_Date (TEXT): 订单日期 yyyy-mm-dd
   - Origin_Port (TEXT): 始发港口，如 PORT04
   - Destination_Port (TEXT): 目的港口，如 PORT09
   - Carrier (TEXT): 承运商，如 V444_0
   - Transit_Days (INT): 运输天数 0-4
   - Service_Level (TEXT): 服务层级 DTP/DTD/CRF
   - Ship_Ahead_Days (INT), Ship_Late_Days (INT)
   - Customer_ID (TEXT), Product_ID (INT), Plant_Code (TEXT)
   - Unit_Quantity (INT): 数量, Weight (REAL): 重量
   - Route (TEXT): 如 'PORT04 → PORT09'
   - Ship_Status (TEXT): 履约状态 On-time/Ahead/Late

2. FreightRates（运费报价表，1540 行）
   - Carrier, orig_port_cd, dest_port_cd (承运商与起止港口)
   - minm_wgh_qty, max_wgh_qty (重量阶梯区间)
   - rate (单位运费率), minimum cost, tpt_day_cnt (合同运输天数)
   - mode_dsc (运输模式 AIR 等), svc_cd, Carrier type

3. WhCapacities（仓库容量表）: Plant ID (主键), [Daily Capacity ] (日处理上限)

4. WhCosts（仓库成本表）: WH (主键), [Cost/unit] (单件仓储成本)

5. ProductsPerPlant（工厂-产品）: [Plant Code], [Product ID]

6. PlantPorts（工厂-港口）: [Plant Code], Port

7. VmiCustomers（VMI 客户）: [Plant Code], Customers

注意：列名含空格或特殊字符的须用方括号或双引号包裹，如 [Daily Capacity ]、[Cost/unit]、[Plant ID]。
"""

SQL_GEN_SYSTEM = (
    "你是供应链物流数据库的 Text-to-SQL 专家。根据用户问题与数据库 schema，"
    "生成一条 SQLite 查询语句。要求：\n"
    "1. 仅生成 SELECT 查询，禁止 INSERT/UPDATE/DELETE/DROP 等写操作；\n"
    "2. 不输出任何解释、前后缀，只输出纯 SQL；\n"
    "3. 列名含空格或特殊字符时用方括号 [ ] 包裹；\n"
    "4. 默认加 LIMIT 限制结果行数（最多 1000 行）；\n"
    "5. SQL 末尾不要加分号。\n"
)

CONCLUSION_SYSTEM = (
    "你是供应链运营分析师。根据用户问题和 SQL 查询结果，用一段简洁的中文给出业务结论。"
    "要求：直击要点，引用关键数字，给出可执行建议，不超过 3 句话。"
)


def _strip_sql(raw: str) -> str:
    """从 LLM 输出中抽取纯 SQL（去掉 markdown 围栏与解释）。"""
    txt = raw.strip()
    m = re.search(r"```(?:sql)?\s*(.*?)```", txt, re.DOTALL)
    if m:
        txt = m.group(1).strip()
    # 去掉可能的解释行（取第一个 SELECT 到结尾或分号）
    idx = txt.lower().find("select")
    if idx > 0:
        txt = txt[idx:]
    txt = txt.rstrip(";").strip()
    return txt


def _pick_chart_type(columns: list[str], rows: list[list[Any]]) -> str:
    """根据结果形态自动选图。"""
    if not rows:
        return "table"
    ncol = len(columns)
    if ncol == 1:
        return "table"
    # 一列类别 + 一列数值 → bar；类别列识别（文本型）
    sample = rows[0]
    cat_idx = None
    num_idx = None
    for i, v in enumerate(sample):
        if isinstance(v, (int, float)) and num_idx is None:
            num_idx = i
        elif not isinstance(v, (int, float)) and cat_idx is None:
            cat_idx = i
    if cat_idx is not None and num_idx is not None:
        if len(rows) <= 6:
            return "pie"
        return "bar"
    if ncol >= 2 and all(isinstance(v, (int, float)) for v in sample):
        return "bar"
    return "table"


async def answer_question(question: str) -> dict:
    """完整 Text-to-SQL 链路。"""
    result = {
        "question": question,
        "sql": "",
        "sql_raw": "",
        "executed": False,
        "columns": [],
        "rows": [],
        "row_count": 0,
        "chart_type": "table",
        "conclusion": "",
        "error": None,
    }

    llm = get_llm_client()

    # 1. 生成 SQL（LLM 调用容错：中转站不通时返回结构化错误而非 500）
    try:
        sql_raw = await llm.ask(
            system=SQL_GEN_SYSTEM + "\n数据库 schema:\n" + SCHEMA_DOC,
            user=f"用户问题：{question}\n\n请生成对应的 SQLite SELECT 语句：",
            temperature=0,
        )
    except Exception as e:
        result["error"] = f"LLM 中转站连接失败：{e}。请在 backend/config.yaml 配置正确的 base_url 与 api_key。"
        result["conclusion"] = result["error"]
        return result
    sql = _strip_sql(sql_raw)
    result["sql"] = sql
    result["sql_raw"] = sql_raw

    # 2. 受控执行
    try:
        columns, rows, _ = run_select(sql, limit=1000)
        result["executed"] = True
        result["columns"] = columns
        result["rows"] = rows
        result["row_count"] = len(rows)
        result["chart_type"] = _pick_chart_type(columns, rows)
    except Exception as e:
        result["error"] = f"SQL 执行失败：{e}"
        # 让大模型读错误并给一句结论
        result["conclusion"] = f"查询未能执行成功：{e}"
        return result

    # 3. 生成结论
    preview = rows[:20]
    try:
        conclusion = await llm.ask(
            system=CONCLUSION_SYSTEM,
            user=(
                f"用户问题：{question}\n"
                f"SQL：{sql}\n"
                f"查询结果列：{columns}\n"
                f"结果数据（前 {len(preview)} 行）：{preview}\n"
                f"总行数：{len(rows)}\n\n请给出业务结论："
            ),
            temperature=0.3,
        )
        result["conclusion"] = conclusion
    except Exception as e:
        result["conclusion"] = f"（结论生成失败：{e}）"

    return result
