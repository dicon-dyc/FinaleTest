"""SHAP 解释 + 改道分流决策路由（对应 FR3/FR4 / 细则 5）。"""
from __future__ import annotations

from fastapi import APIRouter, Query

from ..services import decision_service, explain_service

router = APIRouter(tags=["explain"])


@router.get("/explain/global")
def global_importance(
    origin_port: str | None = Query(None),
    carrier: str | None = Query(None),
    plant: str | None = Query(None),
):
    """SHAP 全局特征重要性（不含大模型叙事，快）。"""
    filters = {"origin_port": origin_port, "carrier": carrier, "plant": plant}
    return explain_service.get_global_importance(filters)


@router.get("/explain/attribution")
async def attribution(
    origin_port: str | None = Query(None),
    carrier: str | None = Query(None),
    plant: str | None = Query(None),
):
    """大模型归因叙事（含 SHAP + 叙事，慢）。"""
    filters = {"origin_port": origin_port, "carrier": carrier, "plant": plant}
    return await explain_service.get_attribution(filters)


@router.get("/decision/reroute")
def reroute_decisions(
    origin_port: str | None = Query(None),
    carrier: str | None = Query(None),
    plant: str | None = Query(None),
):
    """改道分流建议（不含叙事，快）。"""
    filters = {"origin_port": origin_port, "carrier": carrier, "plant": plant}
    return decision_service.get_decisions(filters)


@router.get("/decision/narrative")
async def decision_narrative(
    origin_port: str | None = Query(None),
    carrier: str | None = Query(None),
    plant: str | None = Query(None),
):
    """带大模型叙事的分流建议。"""
    filters = {"origin_port": origin_port, "carrier": carrier, "plant": plant}
    return await decision_service.get_decision_narrative(filters)
