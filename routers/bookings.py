from datetime import date as Date
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Header, Query, Request, Response
from pydantic import AwareDatetime, BaseModel, Field

from services import bookings

from .core import Id, Limit, Offset, Pagination, User

router = APIRouter()
State = Literal["pending", "confirmed", "cancelled"]


class BookingInput(BaseModel):
    resource_id: int = Field(gt=0, lt=2**63)
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    comment: str | None = Field(None, max_length=500)


class Booking(BookingInput):
    id: int
    user_id: int
    status: State
    created_at: datetime
    calendar_data_stale: bool


class Bookings(BaseModel):
    data: list[Booking]
    pagination: Pagination


@router.post("/bookings", status_code=201, response_model=Booking)
async def create(
    body: BookingInput,
    user: User,
    request: Request,
    response: Response,
    idempotency_key: Annotated[UUID, Header()],
):
    row = await bookings.create(
        user.id, idempotency_key, body.model_dump(), request.app.state.calendar
    )
    response.headers["Location"] = f"/api/v1/bookings/{row['id']}"
    return row


@router.get("/bookings", response_model=Bookings)
async def listing(
    user: User,
    resource_id: int | None = Query(None, gt=0, lt=2**63),
    status: State | None = None,
    lower: Annotated[AwareDatetime | None, Query(alias="from")] = None,
    upper: Annotated[AwareDatetime | None, Query(alias="to")] = None,
    sort: str = "starts_at",
    limit: Limit = 20,
    offset: Offset = 0,
):
    return await bookings.listing(
        user.id,
        {"resource_id": resource_id, "status": status, "lower": lower, "upper": upper},
        sort,
        limit,
        offset,
    )


@router.get("/bookings/{booking_id}", response_model=Booking)
async def detail(booking_id: Id, user: User):
    return await bookings.detail(user.id, booking_id)


@router.post("/bookings/{booking_id}/confirm", response_model=Booking)
async def confirm(booking_id: Id, user: User):
    return await bookings.change(user.id, booking_id, "confirmed")


@router.post("/bookings/{booking_id}/cancel", response_model=Booking)
async def cancel(booking_id: Id, user: User):
    return await bookings.change(user.id, booking_id, "cancelled")


@router.get("/resources/{resource_id}/availability")
async def availability(resource_id: Id, date: Date, user: User):
    return await bookings.availability(resource_id, date)
