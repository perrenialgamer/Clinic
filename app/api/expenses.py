"""Expense tracking — admin only."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.audit import record
from app.core.database import get_db
from app.core.deps import require_admin
from app.models.expense import Expense
from app.models.user import User
from app.schemas.clinical import ExpenseCreate, ExpenseOut

router = APIRouter(prefix="/api/expenses", tags=["expenses"])


@router.get("", response_model=list[ExpenseOut])
def list_expenses(
    start: date | None = None,
    end: date | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    stmt = select(Expense)
    if start:
        stmt = stmt.where(Expense.spent_on >= start)
    if end:
        stmt = stmt.where(Expense.spent_on <= end)
    return list(db.scalars(stmt.order_by(Expense.spent_on.desc())))


@router.get("/summary")
def expense_summary(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    rows = db.execute(
        select(Expense.category, func.sum(Expense.amount)).group_by(Expense.category)
    ).all()
    total = db.scalar(select(func.sum(Expense.amount))) or 0
    return {
        "total": float(total),
        "by_category": {cat.value: float(amt) for cat, amt in rows},
    }


@router.post("", response_model=ExpenseOut, status_code=status.HTTP_201_CREATED)
def create_expense(
    payload: ExpenseCreate, db: Session = Depends(get_db), admin: User = Depends(require_admin)
):
    expense = Expense(**payload.model_dump(), recorded_by_id=admin.id)
    db.add(expense)
    db.commit()
    db.refresh(expense)
    record(db, user_id=admin.id, action="expense_create", entity="expense",
           entity_id=expense.id)
    return expense


@router.delete("/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(
    expense_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)
):
    expense = db.get(Expense, expense_id)
    if not expense:
        raise HTTPException(status_code=404, detail="Expense not found.")
    db.delete(expense)
    db.commit()
    record(db, user_id=admin.id, action="expense_delete", entity="expense",
           entity_id=expense_id)
