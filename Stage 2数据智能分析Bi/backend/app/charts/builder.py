"""pyecharts 静态图表构建器 —— 生成 ECharts option JSON，供前端 vue-echarts 渲染。

混合方案：看板静态图在此生成（中规中矩、数据固定）；Text-to-SQL 动态结果由前端直渲。
"""
from __future__ import annotations

import json
from typing import Any

from pyecharts import options as opts
from pyecharts.charts import Bar, Pie, Line

NAVY = "#0f2c4d"
PRIMARY = "#0ea5e9"
GREEN = "#10b981"
AMBER = "#f59e0b"
RED = "#ef4444"
PURPLE = "#8b5cf6"

_AXIS_LABEL = {"color": "#6b7280"}


def _split_line_opts() -> opts.SplitLineOpts:
    """pyecharts SplitLineOpts 包装。"""
    return opts.SplitLineOpts(is_show=True, linestyle_opts=opts.LineStyleOpts(color="#eef2f7"))


def _axis_line_opts() -> opts.AxisLineOpts:
    return opts.AxisLineOpts(linestyle_opts=opts.LineStyleOpts(color="#cbd5e1"))


def _dump(chart) -> dict[str, Any]:
    """将 pyecharts 图表转为 ECharts option dict。"""
    return json.loads(chart.dump_options())


def port_throughput_option(data: list[dict]) -> dict[str, Any]:
    """港口吞吐量柱状图。data: [{port, orders}]"""
    ports = [d["port"] for d in data]
    values = [d["orders"] for d in data]
    colors = []
    for d in data:
        ratio = d.get("ratio", 0)
        colors.append(PRIMARY if ratio > 1 else (AMBER if ratio > 0.5 else "#9ca3af"))

    bar = (
        Bar()
        .add_xaxis(ports)
        .add_yaxis(
            "订单数",
            [{"value": v, "itemStyle": {"color": c}} for v, c in zip(values, colors)],
            bar_width="46%",
            label_opts=opts.LabelOpts(position="top", color="#374151", font_weight="bold"),
        )
        .set_global_opts(
            xaxis_opts=opts.AxisOpts(axisline_opts=_axis_line_opts(), axislabel_opts=_AXIS_LABEL),
            yaxis_opts=opts.AxisOpts(splitline_opts=_split_line_opts(), axislabel_opts=_AXIS_LABEL),
            tooltip_opts=opts.TooltipOpts(trigger="axis", axis_pointer_type="shadow"),
        )
    )
    return _dump(bar)


def status_pie_option(items: list[dict]) -> dict[str, Any]:
    """履约状态分布饼图。items: [{name, value, color}]"""
    pie = (
        Pie()
        .add(
            "",
            [(d["name"], d["value"]) for d in items],
            radius=["42%", "68%"],
            center=["50%", "45%"],
        )
        .set_series_opts(
            label_opts=opts.LabelOpts(formatter="{b}\n{d}%", color="#374151", font_size=11),
            itemstyle_opts={"borderRadius": 6, "borderColor": "#fff", "borderWidth": 2},
        )
        .set_colors([d["color"] for d in items])
        .set_global_opts(
            legend_opts=opts.LegendOpts(pos_bottom=0, legend_icon="circle", textstyle_opts=opts.TextStyleOpts(color="#6b7280", font_size=11)),
            tooltip_opts=opts.TooltipOpts(trigger="item"),
        )
    )
    return _dump(pie)


def carrier_perf_option(carriers: list[dict]) -> dict[str, Any]:
    """承运商绩效双轴图。carriers: [{carrier, orders, late_rate}]"""
    names = [c["carrier"] for c in carriers]
    bar = (
        Bar()
        .add_xaxis(names)
        .add_yaxis(
            "运量",
            [c["orders"] for c in carriers],
            bar_width="40%",
            itemstyle_opts=opts.ItemStyleOpts(color=PRIMARY),
            label_opts=opts.LabelOpts(position="top", color="#374151", font_weight="bold"),
            z=0,
        )
        .extend_axis(
            yaxis=opts.AxisOpts(
                name="延误率%",
                axislabel_opts={"formatter": "{value}%"},
                axisline_opts=opts.AxisLineOpts(),
            )
        )
        .set_global_opts(
            legend_opts=opts.LegendOpts(pos_top=0, legend_icon="circle"),
            tooltip_opts=opts.TooltipOpts(trigger="axis"),
            xaxis_opts=opts.AxisOpts(axisline_opts=_axis_line_opts(), axislabel_opts=_AXIS_LABEL),
            yaxis_opts=opts.AxisOpts(name="运量", splitline_opts=_split_line_opts(), axislabel_opts=_AXIS_LABEL),
        )
    )
    line = (
        Line()
        .add_xaxis(names)
        .add_yaxis(
            "延误率(%)",
            [c["late_rate"] for c in carriers],
            yaxis_index=1,
            is_smooth=True,
            symbol="circle",
            symbol_size=9,
            linestyle_opts=opts.LineStyleOpts(color=RED, width=3),
            itemstyle_opts=opts.ItemStyleOpts(color=RED),
            label_opts=opts.LabelOpts(formatter="{c}%", color=RED, font_weight="bold"),
        )
    )
    bar.overlap(line)
    return _dump(bar)


def plant_utilization_option(plants: list[dict]) -> dict[str, Any]:
    """仓库水位监控横向条形（超载标红）。plants: [{plant, util, cap, orders}] 升序"""
    plants_sorted = sorted(plants, key=lambda x: x["util"])
    names = [p["plant"] for p in plants_sorted]
    data = []
    for p in plants_sorted:
        color = RED if p["util"] >= 100 else (AMBER if p["util"] >= 50 else GREEN)
        data.append({"value": round(p["util"], 1), "itemStyle": {"color": color}})

    bar = (
        Bar()
        .add_xaxis(names)
        .add_yaxis(
            "水位利用率%",
            data,
            bar_width="55%",
            label_opts=opts.LabelOpts(position="right", formatter="{c}%", color="#374151", font_weight="bold", font_size=11),
        )
        .reversal_axis()
        .set_global_opts(
            xaxis_opts=opts.AxisOpts(splitline_opts=_split_line_opts(), axislabel_opts=_AXIS_LABEL),
            yaxis_opts=opts.AxisOpts(axisline_opts=_axis_line_opts(), axislabel_opts={"color": "#374151"}),
            tooltip_opts=opts.TooltipOpts(trigger="axis", axis_pointer_type="shadow"),
        )
    )
    opt = _dump(bar)
    # 容量上限阈值线（100%）
    mark_line = {"silent": True, "symbol": "none", "data": [{"xAxis": 100, "lineStyle": {"color": RED, "type": "dashed", "width": 1.5}, "label": {"formatter": "容量上限 100%", "color": RED, "fontSize": 10, "position": "insideStartTop"}}]}
    opt["series"][0]["markLine"] = mark_line
    return opt


def transit_dist_option(data: list[dict]) -> dict[str, Any]:
    """运输时效分布。data: [{days, count, level}]"""
    bar = (
        Bar()
        .add_xaxis([f"{d['days']}天" for d in data])
        .add_yaxis(
            "订单数",
            [{"value": d["count"], "itemStyle": {"color": {"good": PRIMARY, "warn": AMBER, "bad": RED}.get(d["level"], PRIMARY)}}
             for d in data],
            bar_width="50%",
            label_opts=opts.LabelOpts(position="top", color="#374151", font_size=10),
        )
        .set_global_opts(
            xaxis_opts=opts.AxisOpts(axisline_opts=_axis_line_opts(), axislabel_opts=_AXIS_LABEL),
            yaxis_opts=opts.AxisOpts(splitline_opts=_split_line_opts(), axislabel_opts=_AXIS_LABEL),
            tooltip_opts=opts.TooltipOpts(trigger="axis", axis_pointer_type="shadow"),
        )
    )
    return _dump(bar)


def service_level_option(items: list[dict]) -> dict[str, Any]:
    """服务层级分布饼图。items: [{name, value, color}]"""
    pie = (
        Pie()
        .add("", [(d["name"], d["value"]) for d in items], radius=["42%", "68%"], center=["50%", "45%"])
        .set_series_opts(
            label_opts=opts.LabelOpts(formatter="{b}\n{d}%", color="#374151", font_size=11),
            itemstyle_opts={"borderRadius": 6, "borderColor": "#fff", "borderWidth": 2},
        )
        .set_colors([d["color"] for d in items])
        .set_global_opts(
            legend_opts=opts.LegendOpts(pos_bottom=0, legend_icon="circle", textstyle_opts=opts.TextStyleOpts(color="#6b7280", font_size=11)),
            tooltip_opts=opts.TooltipOpts(trigger="item"),
        )
    )
    return _dump(pie)


def shap_option(features: list[dict]) -> dict[str, Any]:
    """SHAP 全局特征重要性横向条形。features: [{feature, value}] 升序"""
    feats = sorted(features, key=lambda x: x["value"])
    names = [f["feature"] for f in feats]
    palette = ["#a5f3fc", "#67e8f9", "#22d3ee", "#0ea5e9", "#0284c7", AMBER, RED]
    max_v = max((f["value"] for f in feats), default=0)
    data = []
    for i, f in enumerate(feats):
        color = palette[min(i, len(palette) - 1)]
        item = {"value": f["value"], "itemStyle": {"color": color}}
        # 短柱（< 最大值的 20%）标签外置，避免溢出柱体；其余写进柱内
        if max_v and f["value"] / max_v < 0.2:
            item["label"] = {"position": "right", "color": "#374151", "fontWeight": "bold", "fontSize": 11}
        data.append(item)

    bar = (
        Bar()
        .add_xaxis(names)
        .add_yaxis("SHAP 值", data, bar_width="58%",
                   label_opts=opts.LabelOpts(position="insideRight", color="#ffffff", font_weight="bold", font_size=11))
        .reversal_axis()
        .set_global_opts(
            xaxis_opts=opts.AxisOpts(splitline_opts=_split_line_opts(), axislabel_opts=_AXIS_LABEL),
            yaxis_opts=opts.AxisOpts(axisline_opts=_axis_line_opts(), axislabel_opts={"color": "#374151", "fontSize": 12}),
            tooltip_opts=opts.TooltipOpts(trigger="axis", axis_pointer_type="shadow"),
        )
    )
    opt = _dump(bar)
    # 左侧留白避免 y 轴中文特征名裁切；右侧留白容纳短柱外置标签；底部留白容纳 x 轴刻度
    opt["grid"] = {"left": 130, "right": 56, "top": 12, "bottom": 30, "containLabel": False}
    return opt
