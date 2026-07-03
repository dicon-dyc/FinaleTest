"""改道分流智能决策服务（对应 FR4 / 细则 5）。

链路：识别爆仓工厂 → 按 ProductsPerPlant/PlantPorts/剩余容量筛选候选 → 成本估算 → 大模型决策叙事。
"""
from __future__ import annotations

from ..database import build_where, fetch_all
from ..llm import get_llm_client

DECISION_SYSTEM = (
    "你是供应链调度决策专家。基于爆仓工厂与候选分流工厂的信息，用 2-3 句中文给出具体的改道分流建议，"
    "引用空闲产能、共享港口/产品等事实，说明预期收益。"
)

OVERLOAD_THRESHOLD = 100  # 水位利用率 ≥ 100% 视为爆仓


def _load_topology(filters: dict | None = None) -> dict:
    caps = {r["Plant ID"]: r["Daily Capacity "] for r in fetch_all("SELECT * FROM WhCapacities")}
    costs = {r["WH"]: r["Cost/unit"] for r in fetch_all("SELECT * FROM WhCosts")}
    plant_ports = {}
    for r in fetch_all("SELECT * FROM PlantPorts"):
        plant_ports.setdefault(r["Plant Code"], []).append(r["Port"])
    plant_products = {}
    for r in fetch_all("SELECT * FROM ProductsPerPlant"):
        plant_products.setdefault(r["Plant Code"], set()).add(r["Product ID"])
    w, p = build_where(filters)
    orders = fetch_all(
        f"SELECT Plant_Code, COUNT(*) AS orders FROM Processed_OrderList{w} GROUP BY Plant_Code", p
    )
    order_counts = {r["Plant_Code"]: r["orders"] for r in orders}
    return {
        "caps": caps,
        "costs": costs,
        "plant_ports": plant_ports,
        "plant_products": plant_products,
        "order_counts": order_counts,
    }


def _plant_info(plant: str, topo: dict) -> dict:
    cap = topo["caps"].get(plant, 0)
    orders = topo["order_counts"].get(plant, 0)
    util = round(orders / cap * 100, 1) if cap else 0
    return {
        "plant": plant,
        "capacity": cap,
        "orders": orders,
        "utilization": util,
        "cost_per_unit": topo["costs"].get(plant),
        "ports": topo["plant_ports"].get(plant, []),
        "spare_capacity": max(0, cap - orders) if cap else 0,
    }


def identify_overload(topo: dict) -> list[dict]:
    """识别爆仓工厂。"""
    rows = []
    for plant, cap in topo["caps"].items():
        orders = topo["order_counts"].get(plant, 0)
        util = orders / cap * 100 if cap else 0
        if util >= OVERLOAD_THRESHOLD:
            rows.append({
                "plant": plant,
                "capacity": cap,
                "orders": orders,
                "utilization": round(util, 1),
                "ports": topo["plant_ports"].get(plant, []),
            })
    rows.sort(key=lambda x: x["utilization"], reverse=True)
    return rows


def recommend_reroute(source_plant: str, topo: dict, top_n: int = 3) -> list[dict]:
    """为爆仓工厂推荐分流目标。

    候选筛选：有剩余产能 → 同产品可生产(ProductsPerPlant) 或 同港口通道(PlantPorts) 优先 → 按空闲产能降序。
    """
    src_info = _plant_info(source_plant, topo)
    src_products = topo["plant_products"].get(source_plant, set())
    src_ports = set(src_info["ports"])

    candidates = []
    for plant, cap in topo["caps"].items():
        if plant == source_plant:
            continue
        info = _plant_info(plant, topo)
        if info["spare_capacity"] <= 0:
            continue
        same_product = bool(src_products & topo["plant_products"].get(plant, set()))
        same_port = bool(src_ports & set(info["ports"]))
        score = info["spare_capacity"] + (500 if same_product else 0) + (300 if same_port else 0)
        candidates.append({
            "plant": plant,
            "spare_capacity": info["spare_capacity"],
            "utilization": info["utilization"],
            "same_product": same_product,
            "same_port": same_port,
            "cost_per_unit": info["cost_per_unit"],
            "ports": info["ports"],
            "score": score,
        })
    candidates.sort(key=lambda x: x["score"], reverse=True)
    return candidates[:top_n]


def _cost_impact(src_cost, tgt_cost) -> str:
    if src_cost is None or tgt_cost is None:
        return "—"
    diff = round(tgt_cost - src_cost, 2)
    if diff > 0:
        return f"仓储 +¥{diff}/件"
    elif diff < 0:
        return f"仓储 -¥{abs(diff)}/件"
    return "仓储持平"


def get_decisions(filters: dict | None = None) -> dict:
    """汇总所有爆仓工厂的分流建议（基于筛选后的订单量计算水位）。"""
    topo = _load_topology(filters)
    overloads = identify_overload(topo)
    decisions = []
    for ov in overloads:
        targets = recommend_reroute(ov["plant"], topo)
        src_cost = topo["costs"].get(ov["plant"])
        for t in targets:
            t["cost_impact"] = _cost_impact(src_cost, t["cost_per_unit"])
        decisions.append({"source": ov, "targets": targets})
    return {
        "overloads": overloads,
        "decisions": decisions,
        "threshold": OVERLOAD_THRESHOLD,
    }


async def get_decision_narrative(filters: dict | None = None) -> dict:
    """带大模型叙事的决策汇总。"""
    data = get_decisions(filters)
    if not data["decisions"]:
        return {**data, "narrative": "当前筛选条件下无爆仓工厂，无需分流。"}
    llm = get_llm_client()
    lines = []
    for d in data["decisions"][:2]:
        src = d["source"]
        lines.append(
            f"爆仓工厂 {src['plant']}（水位 {src['utilization']}%，容量 {src['capacity']}，订单 {src['orders']}）"
        )
        for t in d["targets"]:
            tags = []
            if t["same_product"]:
                tags.append("同产品可生产")
            if t["same_port"]:
                tags.append("同港口通道")
            lines.append(
                f"  → 候选 {t['plant']}：空闲 {t['spare_capacity']}，水位 {t['utilization']}%，"
                f"成本影响 {t['cost_impact']}，{'、'.join(tags) if tags else '需调整'}"
            )
    try:
        narrative = await llm.ask(
            system=DECISION_SYSTEM,
            user="以下是爆仓工厂与分流候选：\n" + "\n".join(lines) + "\n\n请给出具体改道分流建议与预期收益：",
            temperature=0.4,
        )
    except Exception as e:
        narrative = f"（大模型决策叙事生成失败：{e}）"
    return {**data, "narrative": narrative}
