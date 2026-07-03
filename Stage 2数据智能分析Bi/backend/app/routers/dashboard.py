"""BI 看板路由（对应 FR1 / 细则 4），支持可选的筛选参数。"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Query

from ..services import dashboard_service

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


def _filters(origin_port: Optional[str] = Query(None), carrier: Optional[str] = Query(None), plant: Optional[str] = Query(None)) -> dict | None:
    f = {}
    if origin_port:
        f["origin_port"] = origin_port
    if carrier:
        f["carrier"] = carrier
    if plant:
        f["plant"] = plant
    return f or None


@router.get("/filter-options")
def filter_options():
    return dashboard_service.get_filter_options()


@router.get("/all")
def get_all(origin_port: Optional[str] = Query(None), carrier: Optional[str] = Query(None), plant: Optional[str] = Query(None)):
    return dashboard_service.get_all(_filters(origin_port, carrier, plant))


@router.get("/kpi")
def get_kpi(origin_port: Optional[str] = Query(None), carrier: Optional[str] = Query(None), plant: Optional[str] = Query(None)):
    return dashboard_service.get_kpi(_filters(origin_port, carrier, plant))


@router.get("/port_throughput")
def get_port_throughput(origin_port: Optional[str] = Query(None), carrier: Optional[str] = Query(None), plant: Optional[str] = Query(None)):
    return dashboard_service.get_port_throughput(_filters(origin_port, carrier, plant))


@router.get("/status")
def get_status(origin_port: Optional[str] = Query(None), carrier: Optional[str] = Query(None), plant: Optional[str] = Query(None)):
    return dashboard_service.get_status_distribution(_filters(origin_port, carrier, plant))


@router.get("/carrier")
def get_carrier(origin_port: Optional[str] = Query(None), carrier: Optional[str] = Query(None), plant: Optional[str] = Query(None)):
    return dashboard_service.get_carrier_performance(_filters(origin_port, carrier, plant))


@router.get("/plant")
def get_plant(origin_port: Optional[str] = Query(None), carrier: Optional[str] = Query(None), plant: Optional[str] = Query(None)):
    return dashboard_service.get_plant_utilization(_filters(origin_port, carrier, plant))


@router.get("/transit")
def get_transit(origin_port: Optional[str] = Query(None), carrier: Optional[str] = Query(None), plant: Optional[str] = Query(None)):
    return dashboard_service.get_transit_distribution(_filters(origin_port, carrier, plant))


@router.get("/service")
def get_service(origin_port: Optional[str] = Query(None), carrier: Optional[str] = Query(None), plant: Optional[str] = Query(None)):
    return dashboard_service.get_service_level(_filters(origin_port, carrier, plant))
