from repositories import db, equipment

from .accounts import Problem, get_room, require_admin


async def catalog():
    async with db.transaction() as c:
        return dict(data=await equipment.catalog(c))


async def create(user, name):
    require_admin(user)
    async with db.transaction() as c:
        item = await equipment.create(c, name)
        if not item:
            raise Problem("INVALID_STATE", "Название уже используется")
        return item


async def attach(user, rid, eid):
    require_admin(user)
    async with db.transaction() as c:
        await get_room(c, rid)
        if not await equipment.exists(c, eid):
            raise Problem("NOT_FOUND", "Оборудование не найдено")
        link = await equipment.attach(c, rid, eid)
        if not link:
            raise Problem("INVALID_STATE", "Оборудование уже привязано")
        return link


async def detach(user, rid, eid):
    require_admin(user)
    async with db.transaction() as c:
        if not await equipment.detach(c, rid, eid):
            raise Problem("NOT_FOUND", "Связь не найдена")
