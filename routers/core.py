from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from services import accounts

router = APIRouter()


async def current(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))
    ],
):
    return await accounts.identify(credentials.credentials if credentials else "")


User = Annotated[object, Depends(current)]
Limit = Annotated[int, Query(ge=1)]
Offset = Annotated[int, Query(ge=0, lt=2**63)]
Id = Annotated[int, Path(gt=0, lt=2**63)]


class Login(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class Token(BaseModel):
    access_token: str
    token_type: str


class RoomInput(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    capacity: int = Field(ge=1, le=500)
    is_active: bool = True


class Room(RoomInput):
    id: int
    created_at: datetime


class Pagination(BaseModel):
    total: int
    offset: int
    limit: int
    has_more: bool


class Rooms(BaseModel):
    data: list[Room]
    pagination: Pagination


@router.get("/health")
async def health():
    return await accounts.health()


@router.post("/auth/token", response_model=Token)
async def login(body: Login):
    return await accounts.login(body.username, body.password)


@router.get("/resources", response_model=Rooms)
async def rooms(
    user: User,
    equipment_id: int | None = Query(None, gt=0, lt=2**63),
    is_active: bool | None = None,
    limit: Limit = 20,
    offset: Offset = 0,
):
    return await accounts.rooms(is_active, limit, offset, equipment_id)


@router.get("/resources/{resource_id}", response_model=Room)
async def detail(resource_id: Id, user: User):
    return await accounts.detail(resource_id)


@router.post("/resources", status_code=201, response_model=Room)
async def create(body: RoomInput, user: User, response: Response):
    room = await accounts.create(user, body.model_dump())
    response.headers["Location"] = f"/api/v1/resources/{room.id}"
    return room
