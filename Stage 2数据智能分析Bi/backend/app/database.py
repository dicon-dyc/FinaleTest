"""SQLite 数据库连接与查询辅助。"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from typing import Any, Iterator

from .config import get_settings


def _connect() -> sqlite3.Connection:
    settings = get_settings()
    conn = sqlite3.connect(settings.db_path)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    conn = _connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def fetch_all(sql: str, params: tuple = ()) -> list[dict]:
    with get_conn() as conn:
        cur = conn.execute(sql, params)
        return [dict(r) for r in cur.fetchall()]


def fetch_one(sql: str, params: tuple = ()) -> dict | None:
    with get_conn() as conn:
        cur = conn.execute(sql, params)
        row = cur.fetchone()
        return dict(row) if row else None


def run_select(sql: str, params: tuple = (), limit: int = 1000) -> tuple[list[str], list[list[Any]], int]:
    """受控 SELECT 执行：返回 (列名, 行数据, 实际行数)。仅允许 SELECT。

    安全：拒绝非 SELECT 语句；强制 LIMIT 上限。
    """
    stripped = sql.strip().lstrip("(").strip()
    low = stripped.lower()
    if not low.startswith("select"):
        raise ValueError("仅允许执行 SELECT 语句")
    if any(kw in low for kw in ("insert", "update", "delete", "drop", "alter", "pragma", "attach")):
        raise ValueError("检测到禁用关键字，仅允许只读 SELECT")

    if "limit" not in low:
        sql = f"{sql.rstrip(';')} LIMIT {limit}"
        eff_limit = limit
    else:
        eff_limit = limit

    with get_conn() as conn:
        cur = conn.execute(sql, params)
        rows = cur.fetchall()
        columns = [d[0] for d in cur.description] if cur.description else []
    return columns, [list(r) for r in rows], eff_limit


# Processed_OrderList 的筛选维度映射（explain / decision 共用）
_ORDER_FILTER_MAP = {"origin_port": "Origin_Port", "carrier": "Carrier", "plant": "Plant_Code"}


def build_where(filters: dict | None) -> tuple[str, tuple]:
    """根据 {origin_port, carrier, plant} 构造 WHERE 子句。

    返回 (where_sql, params)，where_sql 为 " WHERE ..." 或空串，可直接拼到 FROM 之后。
    JOIN 场景下也合法（WHERE 跟在 ON 之后）。
    """
    if not filters:
        return "", ()
    parts, params = [], []
    for key, col in _ORDER_FILTER_MAP.items():
        val = filters.get(key)
        if val:
            parts.append(f"{col} = ?")
            params.append(val)
    if parts:
        return " WHERE " + " AND ".join(parts), tuple(params)
    return "", ()

