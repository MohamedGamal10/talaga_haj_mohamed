"""Buyer report (legacy /reports/buyer): what a Buyer took, with a per-type summary."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel
from sqlalchemy import case, func, select

from app.auth.deps import DbSession
from app.exits_service import money
from app.models import Exit, PotatoType, ReviewStatus
from app.reports.common import ReportFilter, TypeRef, exit_figures, where_for
from app.reports.router import router


class BuyerTypeRow(BaseModel):
    potato_type: TypeRef
    weight: float  # awaiting exits included
    sacks: int
    total_sales: Decimal  # priced exits only


class BuyerOut(BaseModel):
    total_weight: float
    total_sacks: int
    total_sales: Decimal
    avg_price: Decimal | None  # priced sales / priced weight; None when nothing is priced
    awaiting_count: int
    awaiting_weight: float
    potato_types: list[BuyerTypeRow]


@router.get("/buyer")
def buyer_report(db: DbSession, buyer_id: int | None = None, seller_id: int | None = None,
                 date_from: date | None = None, date_to: date | None = None) -> BuyerOut:
    f = ReportFilter(buyer_id=buyer_id, seller_id=seller_id, date_from=date_from, date_to=date_to)
    exits = exit_figures(db, f)
    priced = Exit.review_status == ReviewStatus.NONE.value
    rows = db.execute(
        select(PotatoType.id, PotatoType.name, func.sum(Exit.weight), func.sum(Exit.sacks_count),
               func.coalesce(func.sum(case((priced, Exit.total_price), else_=0.0)), 0.0))
        .join(PotatoType, PotatoType.id == Exit.potato_type_id).where(*where_for(Exit, f))
        .group_by(PotatoType.id, PotatoType.name).order_by(PotatoType.name, PotatoType.id)).all()
    types = [BuyerTypeRow(potato_type=TypeRef(id=i, name=n), weight=float(w), sacks=int(s),
                          total_sales=money(sales) or Decimal("0.00")) for i, n, w, s, sales in rows]
    return BuyerOut(total_weight=exits.weight, total_sacks=exits.sacks, total_sales=exits.sales, avg_price=exits.avg_price,
                    awaiting_count=exits.awaiting_count, awaiting_weight=exits.awaiting_weight, potato_types=types)
