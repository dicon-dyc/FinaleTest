"""Text-to-SQL 路由（对应 FR2 / 细则 4）。"""
from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from ..services import query_service

router = APIRouter(prefix="/query", tags=["query"])


class QueryRequest(BaseModel):
    question: str


@router.post("")
async def ask(req: QueryRequest):
    """自然语言 → SQL → 图表 → 结论。"""
    return await query_service.answer_question(req.question)
