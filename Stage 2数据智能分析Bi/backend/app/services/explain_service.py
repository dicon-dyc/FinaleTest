"""SHAP 模型解释服务（对应 FR3 / 细则 5）。

链路：构造特征矩阵（支持筛选子集）→ LightGBM 训练（标签 Ship_Status=Late）→ SHAP 全局重要性 → 大模型归因叙事（基于真实动态业务事实）。
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..charts import builder
from ..database import build_where, fetch_all, fetch_one
from ..llm import get_llm_client

FEATURE_NAMES = [
    "plant_util",        # 工厂水位利用率
    "carrier_late_rate", # 承运商历史延误率
    "weight",            # 重量
    "is_dtp",            # 服务层级 DTP
    "transit_days",      # 中转天数
    "unit_quantity",     # 订单数量
    "is_ahead",          # 是否提前发货标记
]

LABEL_MAP = {
    "plant_util": "工厂水位利用率",
    "carrier_late_rate": "承运商历史延误率",
    "weight": "重量(Weight)",
    "is_dtp": "服务层级(DTP)",
    "transit_days": "中转天数",
    "unit_quantity": "订单数量",
    "is_ahead": "提前发货标记",
}

ATTRIBUTION_SYSTEM = (
    "你是供应链数据分析师。根据 SHAP 特征重要性排名与业务事实，用 2-3 句中文解释延误的根因。"
    "先点明 SHAP 排名最靠前的特征及其业务含义，再结合给出的业务事实给出可执行洞察。不要编造未提供的数据。"
)

MIN_SAMPLES = 80  # 训练 SHAP 的最小样本量


def _load_dataset(filters: dict | None = None) -> tuple[pd.DataFrame, pd.Series]:
    """从 DB 构造特征矩阵与标签（可按筛选子集）。"""
    w, p = build_where(filters)
    orders = fetch_all(f"SELECT * FROM Processed_OrderList{w}", p)
    df = pd.DataFrame(orders)

    cap = {r["Plant ID"]: r["Daily Capacity "] for r in fetch_all("SELECT * FROM WhCapacities")}
    plant_counts = df.groupby("Plant_Code").size().to_dict()
    plant_util = {pl: plant_counts.get(pl, 0) / cap.get(pl, 1) * 100 for pl in plant_counts}
    df["plant_util"] = df["Plant_Code"].map(plant_util).fillna(50)

    carrier_stats = df.groupby("Carrier")["Ship_Status"].apply(lambda s: (s == "Late").mean() * 100).to_dict()
    df["carrier_late_rate"] = df["Carrier"].map(carrier_stats).fillna(5)

    df["weight"] = pd.to_numeric(df["Weight"], errors="coerce").fillna(0)
    df["is_dtp"] = (df["Service_Level"] == "DTP").astype(int)
    df["transit_days"] = pd.to_numeric(df["Transit_Days"], errors="coerce").fillna(1)
    df["unit_quantity"] = pd.to_numeric(df["Unit_Quantity"], errors="coerce").fillna(0)
    df["is_ahead"] = pd.to_numeric(df["Ship_Ahead_Days"], errors="coerce").fillna(0).gt(0).astype(int)

    X = df[FEATURE_NAMES].astype(float)
    y = (df["Ship_Status"] == "Late").astype(int)
    return X, y


def _train_model(X: pd.DataFrame, y: pd.Series):
    from lightgbm import LGBMClassifier

    model = LGBMClassifier(
        n_estimators=120, max_depth=5, learning_rate=0.05,
        class_weight="balanced", verbosity=-1, random_state=42,
    )
    model.fit(X, y)
    return model


def _empty_result(reason: str) -> dict:
    return {
        "features": [],
        "option": builder.shap_option([]),
        "model_accuracy": 0.0,
        "sample_size": 0,
        "late_rate": 0.0,
        "narrative": f"当前筛选条件下样本不足（{reason}），无法训练 SHAP 模型。请放宽筛选范围。",
        "insufficient": True,
    }


def get_global_importance(filters: dict | None = None) -> dict:
    """SHAP 全局特征重要性（基于筛选子集）。样本不足时降级。"""
    X, y = _load_dataset(filters)
    if len(y) < MIN_SAMPLES or y.nunique() < 2:
        return _empty_result(f"仅 {len(y)} 行或单一类别")

    model = _train_model(X, y)
    import shap

    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(X)
    if isinstance(shap_values, list):
        sv = shap_values[1]
    elif shap_values.ndim == 3:
        sv = shap_values[:, :, 1]
    else:
        sv = shap_values

    mean_abs = np.abs(sv).mean(axis=0)
    feats = [{"feature": FEATURE_NAMES[i], "value": round(float(mean_abs[i]), 4)} for i in range(len(FEATURE_NAMES))]
    feats.sort(key=lambda x: x["value"], reverse=True)
    labeled = [{"feature": LABEL_MAP.get(f["feature"], f["feature"]), "value": f["value"]} for f in feats]

    acc = float(model.score(X, y))
    return {
        "features": labeled,
        "option": builder.shap_option(labeled),
        "model_accuracy": round(acc, 3),
        "sample_size": int(len(y)),
        "late_rate": round(float(y.mean() * 100), 1),
        "insufficient": False,
    }


def _business_facts(filters: dict | None) -> str:
    """动态查询当前筛选下的真实业务事实，供大模型归因（不再硬编码）。"""
    w, p = build_where(filters)
    and_clause = w.replace("WHERE", "AND") if w else ""

    facts = []
    # 水位最高的工厂
    pr = fetch_one(
        f"""SELECT o.Plant_Code AS plant, COUNT(*) AS orders, wc.[Daily Capacity ] AS cap,
                  ROUND(COUNT(*)*100.0/wc.[Daily Capacity ],1) AS util
           FROM Processed_OrderList o JOIN WhCapacities wc ON wc.[Plant ID]=o.Plant_Code{and_clause}
           GROUP BY o.Plant_Code ORDER BY util DESC LIMIT 1""",
        p,
    )
    if pr and pr["util"] >= 100:
        facts.append(f"水位最高的工厂 {pr['plant']} 利用率达 {pr['util']}%（订单 {pr['orders']} / 容量 {pr['cap']}），已超载")
    elif pr:
        facts.append(f"水位最高的工厂 {pr['plant']} 利用率 {pr['util']}%（未超载）")

    # 延误率最高的承运商
    cr = fetch_one(
        f"""SELECT Carrier AS carrier, COUNT(*) AS total,
                  ROUND(SUM(CASE WHEN Ship_Status='Late' THEN 1.0 ELSE 0 END)/COUNT(*)*100,1) AS late_rate
           FROM Processed_OrderList{w} GROUP BY Carrier ORDER BY late_rate DESC LIMIT 1""",
        p,
    )
    if cr:
        facts.append(f"延误率最高的承运商 {cr['carrier']} 为 {cr['late_rate']}%（运量 {cr['total']}）")

    # 整体延误率
    tr = fetch_one(f"SELECT COUNT(*) AS total, SUM(CASE WHEN Ship_Status='Late' THEN 1 ELSE 0 END) AS late FROM Processed_OrderList{w}", p)
    if tr and tr["total"]:
        overall = round(tr["late"] / tr["total"] * 100, 1)
        facts.append(f"整体延误率 {overall}%（{tr['late']}/{tr['total']}）")

    return "；".join(facts) if facts else "无显著业务事实"


async def get_attribution(filters: dict | None = None) -> dict:
    """大模型把 SHAP 值 + 真实业务事实翻译成归因叙事。"""
    importance = get_global_importance(filters)
    if importance.get("insufficient"):
        return importance

    top3 = importance["features"][:3]
    facts = _business_facts(filters)
    llm = get_llm_client()
    try:
        narrative = await llm.ask(
            system=ATTRIBUTION_SYSTEM,
            user=(
                "SHAP 特征重要性排名（前3）：\n"
                + "\n".join(f"{i+1}. {f['feature']}（SHAP={f['value']}）" for i, f in enumerate(top3))
                + f"\n\n当前筛选下的业务事实：{facts}。\n"
                + "模型准确率 {acc}，样本量 {n}。\n\n请给出延误根因分析：".format(
                    acc=importance["model_accuracy"], n=importance["sample_size"])
            ),
            temperature=0.4,
        )
    except Exception as e:
        narrative = f"（大模型归因生成失败：{e}）"
    return {**importance, "narrative": narrative}
