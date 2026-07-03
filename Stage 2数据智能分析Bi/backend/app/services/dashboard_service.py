"""BI 看板数据服务 —— 直接从 SQLite 查询真实聚合数据，支持多维度筛选。"""
from __future__ import annotations

from ..database import fetch_all, fetch_one
from ..charts import builder

_FILTER_MAP = {"origin_port": "Origin_Port", "carrier": "Carrier", "plant": "Plant_Code"}


def _where(filters: dict | None) -> tuple[str, tuple]:
    if not filters:
        return "", ()
    parts = []
    params = []
    for key, col in _FILTER_MAP.items():
        val = filters.get(key)
        if val:
            parts.append(f"{col} = ?")
            params.append(val)
    if parts:
        return " WHERE " + " AND ".join(parts), tuple(params)
    return "", ()


def get_filter_options() -> dict:
    """返回可供筛选的字段取值列表。"""
    return {
        "origin_port": [r["Origin_Port"] for r in fetch_all(
            "SELECT DISTINCT Origin_Port FROM Processed_OrderList ORDER BY Origin_Port")],
        "carrier": [r["Carrier"] for r in fetch_all(
            "SELECT DISTINCT Carrier FROM Processed_OrderList ORDER BY Carrier")],
        "plant": [r["Plant_Code"] for r in fetch_all(
            "SELECT DISTINCT Plant_Code FROM Processed_OrderList ORDER BY Plant_Code")],
    }


def get_kpi(filters: dict | None = None) -> dict:
    w, p = _where(filters)
    total = fetch_one(f"SELECT COUNT(*) AS c FROM Processed_OrderList{w}", p)["c"]
    status = fetch_all(f"SELECT Ship_Status, COUNT(*) AS c FROM Processed_OrderList{w} GROUP BY Ship_Status", p)
    status_map = {r["Ship_Status"]: r["c"] for r in status}
    ontime = status_map.get("On-time", 0)
    late = status_map.get("Late", 0)
    otif = round(ontime / total * 100, 1) if total else 0
    avg_tpt = fetch_one(f"SELECT ROUND(AVG(Transit_Days), 2) AS v FROM Processed_OrderList{w}", p)["v"] or 0

    # 仓储成本：JOIN 后直接接 WHERE（无筛选时 w 为空串，SQL 仍合法）
    cost_row = fetch_one(
        f"""SELECT ROUND(SUM(o.Unit_Quantity * wc.[Cost/unit]), 0) AS wh_cost
            FROM Processed_OrderList o JOIN WhCosts wc ON wc.WH = o.Plant_Code{w}""", p
    )
    wh_cost = (cost_row["wh_cost"] or 0) if cost_row else 0
    total_cost = round(wh_cost / 1_000_000, 2) if wh_cost else 0

    return {
        "total_orders": total,
        "otif": otif,
        "late": late,
        "avg_transit_days": avg_tpt,
        "total_cost_m": total_cost,
        "wh_cost_m": round(wh_cost / 1_000_000, 2),
        "freight_cost_m": 0,
    }



def get_port_throughput(filters: dict | None = None) -> dict:
    w, p = _where(filters)
    rows = fetch_all(
        f"SELECT Origin_Port AS port, COUNT(*) AS orders FROM Processed_OrderList{w} GROUP BY Origin_Port ORDER BY orders DESC", p
    )
    total = sum(r["orders"] for r in rows) or 1
    for r in rows:
        r["ratio"] = round(r["orders"] / total * 100, 1)
    return {"data": rows, "option": builder.port_throughput_option(rows)}


def get_status_distribution(filters: dict | None = None) -> dict:
    w, p = _where(filters)
    rows = fetch_all(f"SELECT Ship_Status AS name, COUNT(*) AS value FROM Processed_OrderList{w} GROUP BY Ship_Status", p)
    color_map = {"On-time": "#10b981", "Ahead": "#f59e0b", "Late": "#ef4444"}
    for r in rows:
        r["color"] = color_map.get(r["name"], "#0ea5e9")
    return {"data": rows, "option": builder.status_pie_option(rows)}


def get_carrier_performance(filters: dict | None = None) -> dict:
    w, p = _where(filters)
    rows = fetch_all(
        f"""SELECT Carrier AS carrier, COUNT(*) AS orders,
                  SUM(CASE WHEN Ship_Status='Late' THEN 1 ELSE 0 END) AS late,
                  ROUND(SUM(CASE WHEN Ship_Status='Late' THEN 1.0 ELSE 0 END)/COUNT(*)*100, 1) AS late_rate
           FROM Processed_OrderList{w} GROUP BY Carrier ORDER BY orders DESC""", p
    )
    return {"data": rows, "option": builder.carrier_perf_option(rows)}


def get_plant_utilization(filters: dict | None = None) -> dict:
    w, p = _where(filters)
    rows = fetch_all(
        f"""SELECT o.Plant_Code AS plant, COUNT(o.Order_ID) AS orders,
                  wc.[Daily Capacity ] AS cap,
                  ROUND(COUNT(o.Order_ID)*100.0/wc.[Daily Capacity ], 1) AS util
           FROM Processed_OrderList o
           JOIN WhCapacities wc ON wc.[Plant ID] = o.Plant_Code{w}
           GROUP BY o.Plant_Code ORDER BY util DESC""", p
    )
    overload_count = sum(1 for r in rows if r["util"] >= 100)
    return {"data": rows, "overload_count": overload_count, "option": builder.plant_utilization_option(rows)}


def get_transit_distribution(filters: dict | None = None) -> dict:
    w, p = _where(filters)
    rows = fetch_all(
        f"SELECT Transit_Days AS days, COUNT(*) AS count FROM Processed_OrderList{w} GROUP BY Transit_Days ORDER BY days", p
    )
    for r in rows:
        if r["days"] >= 4:
            r["level"] = "bad"
        elif r["days"] >= 3:
            r["level"] = "warn"
        else:
            r["level"] = "good"
    return {"data": rows, "option": builder.transit_dist_option(rows)}


def get_service_level(filters: dict | None = None) -> dict:
    w, p = _where(filters)
    rows = fetch_all(f"SELECT Service_Level AS name, COUNT(*) AS value FROM Processed_OrderList{w} GROUP BY Service_Level", p)
    color_map = {"DTP": "#0ea5e9", "DTD": "#8b5cf6", "CRF": "#f59e0b"}
    for r in rows:
        r["color"] = color_map.get(r["name"], "#0ea5e9")
    return {"data": rows, "option": builder.service_level_option(rows)}


def get_all(filters: dict | None = None) -> dict:
    return {
        "kpi": get_kpi(filters),
        "port_throughput": get_port_throughput(filters),
        "status": get_status_distribution(filters),
        "carrier": get_carrier_performance(filters),
        "plant": get_plant_utilization(filters),
        "transit": get_transit_distribution(filters),
        "service": get_service_level(filters),
    }
