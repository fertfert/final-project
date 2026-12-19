from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from services import equipment

from .core import Id, User

router = APIRouter()


class ItemInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=100)


class Item(ItemInput):
    id: int


class Catalog(BaseModel):
    data: list[Item]


class LinkInput(BaseModel):
    equipment_id: int = Field(gt=0, lt=2**63)


class Link(LinkInput):
    resource_id: int


@router.get("/equipment", response_model=Catalog)
async def catalog(user: User):
    return await equipment.catalog()


@router.post("/equipment", status_code=201, response_model=Item)
async def create(user: User, body: ItemInput):
    return await equipment.create(user, body.name)


@router.post("/resources/{resource_id}/equipment", status_code=201, response_model=Link)
async def attach(user: User, resource_id: Id, body: LinkInput):
    return await equipment.attach(user, resource_id, body.equipment_id)


@router.delete("/resources/{resource_id}/equipment/{equipment_id}", status_code=204)
async def detach(user: User, resource_id: Id, equipment_id: Id):
    await equipment.detach(user, resource_id, equipment_id)
