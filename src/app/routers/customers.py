from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..auth import verify_api_key
from ..database import get_db
from ..models import Customer
from ..schemas import CustomerCreate, CustomerOut, CustomerPage, CustomerUpdate

router = APIRouter(
    prefix="/customers", tags=["customers"], dependencies=[Depends(verify_api_key)]
)

DbSession = Annotated[Session, Depends(get_db)]
CustomerId = Annotated[int, Path(ge=1, le=2_147_483_647)]


def get_or_404(db: Session, customer_id: int) -> Customer:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(404, "Customer not found")
    return customer


def commit_or_409(db: Session) -> None:
    """The database's unique index catches duplicates, even concurrent ones."""
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Email already exists")


@router.post("", response_model=CustomerOut, status_code=201)
def create_customer(data: CustomerCreate, db: DbSession):
    customer = Customer(**data.model_dump())
    db.add(customer)
    commit_or_409(db)
    db.refresh(customer)
    return customer


@router.get("", response_model=CustomerPage)
def list_customers(
    db: DbSession,
    page: Annotated[int, Query(ge=1, le=1_000_000)] = 1,
    per_page: Annotated[int, Query(ge=1, le=100)] = 10,
    name: Annotated[str | None, Query(description="Search by part of the name")] = None,
):
    query = select(Customer)
    if name:
        query = query.where(Customer.name.icontains(name, autoescape=True))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    items = db.scalars(
        query.order_by(Customer.id).offset((page - 1) * per_page).limit(per_page)
    ).all()
    return {"items": items, "page": page, "per_page": per_page, "total": total}


@router.get("/{customer_id}", response_model=CustomerOut)
def get_customer(customer_id: CustomerId, db: DbSession):
    return get_or_404(db, customer_id)


@router.put("/{customer_id}", response_model=CustomerOut)
def update_customer(customer_id: CustomerId, data: CustomerUpdate, db: DbSession):
    customer = get_or_404(db, customer_id)
    for field, value in data.model_dump().items():
        setattr(customer, field, value)
    commit_or_409(db)
    db.refresh(customer)
    return customer


@router.delete("/{customer_id}", status_code=204)
def delete_customer(customer_id: CustomerId, db: DbSession):
    db.delete(get_or_404(db, customer_id))
    db.commit()
    return Response(status_code=204)
